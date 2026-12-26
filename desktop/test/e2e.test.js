'use strict';
/* The real program core against the real Flask server (a throw-away database): linking, licence, download with a
   picture, offline solving, quota, sync, unlinking from the other side. Needs python3 with the project requirements. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createApi, ApiError } = require('../src/core/api');
const { AppService } = require('../src/core/service');
const { tmpVault } = require('./helpers');

const PORT = 5700 + Math.floor(Math.random() * 200);
const BASE = `http://127.0.0.1:${PORT}`;
let server; let info; let dbDir;

function startServer() {
  dbDir = fs.mkdtempSync(path.join(os.tmpdir(), 'maradtest-e2e-'));
  return new Promise((resolve, reject) => {
    server = spawn('python3', ['-I', path.join(__dirname, 'e2e_server.py'), String(PORT), path.join(dbDir, 'e2e.db')], { stdio: ['ignore', 'pipe', 'pipe'] });
    let buf = ''; let err = '';
    server.stderr.on('data', (d) => { err += d; });
    server.stdout.on('data', (d) => {
      buf += d;
      const m = buf.match(/READY (.*)\n/);
      if (m) resolve(JSON.parse(m[1]));
    });
    server.on('exit', (code) => reject(new Error(`server stopped (${code}): ${err.slice(-800)}`)));
    setTimeout(() => reject(new Error(`server did not start: ${err.slice(-800)}`)), 40000);
  });
}

function makeService(net) {
  const { vault } = tmpVault();
  const clock = { t: Date.now() };
  const fetchImpl = (...a) => (net.online ? fetch(...a) : Promise.reject(new TypeError('network down')));
  const svc = new AppService({ vault, hostLabel: 'E2E-PC', clock: () => clock.t, apiFactory: (getToken) => createApi({ baseUrl: BASE, getToken, fetchImpl, timeoutMs: 15000 }) });
  return { svc, vault, clock };
}

test.before(async () => { info = await startServer(); });
test.after(() => { if (server) server.kill(); });

test('end to end: link, download, solve offline, sync, quota, unlink', async () => {
  const net = { online: true };
  const { svc, vault, clock } = makeService(net);

  let st = await svc.link(info.code);
  assert.equal(st.linked, true);
  assert.equal(st.licenceOk, true);
  assert.deepEqual(st.tests.map((t) => [t.id, t.attemptsLeft, t.downloaded]), [[info.test_id, 2, false]]);
  assert.ok(!st.tests.some((t) => t.id === info.other_id));

  const progress = [];
  st = await svc.download(info.test_id, (p) => progress.push(p));
  assert.equal(st.tests[0].downloaded, true);
  assert.deepEqual(progress[progress.length - 1], { done: 1, total: 1 });
  const q1 = svc.startSession(info.test_id, 'test').questions.find((q) => q.id === 1);
  assert.match(q1.imageRef, /^[a-f0-9]{32}$/);
  assert.match(svc.getImage(info.test_id, q1.imageRef), /^data:image\/png;base64,/);
  assert.equal(svc.getImage(info.test_id, 'f'.repeat(32)), null);
  assert.throws(() => svc.getImage(info.test_id, '../../x'), /bad_ref/);
  svc.sessions.clear();

  // the data on disk is encrypted: no question text in any file
  const files = fs.readdirSync(vault.dir);
  assert.ok(files.length >= 3);
  for (const f of files) assert.ok(!fs.readFileSync(path.join(vault.dir, f)).includes('Question 1'));

  // offline: two attempts, the third is refused locally; results wait
  net.online = false;
  for (let i = 0; i < 2; i++) {
    const s = svc.startSession(info.test_id, 'test');
    for (const q of s.questions) assert.equal(svc.answer(s.sessionId, q.id, 0).correct, true);
    const fin = await svc.finish(s.sessionId);
    assert.deepEqual([fin.result.percent, fin.result.passed, fin.result.status], [100, true, 'pending']);
  }
  assert.throws(() => svc.startSession(info.test_id, 'test'), /no_attempts/);
  assert.equal(svc.status().pending, 2);
  assert.equal(svc.history()[0].status, 'pending');

  // back online: sent once, confirmed by the server
  net.online = true;
  st = await svc.refresh();
  assert.equal(st.pending, 0);
  assert.deepEqual(svc.history().map((h) => h.status), ['saved', 'saved']);
  assert.equal(st.tests[0].attemptsLeft, 0);
  assert.deepEqual(await svc.syncResults(), { sent: 0 });                            // nothing is sent twice

  // a changed licence file is not trusted
  const real = svc.state.licence;
  svc.state.licence = { ...real, payload: real.payload.replace('"attempts_left":0', '"attempts_left":50') };
  assert.equal(svc.status().licenceOk, false);
  assert.throws(() => svc.startSession(info.test_id, 'test'), /no_licence/);
  svc.state.licence = real;

  // the clock set back is noticed, a plan that ended stops the test
  clock.t -= 3 * 3600e3;
  assert.equal(svc.status().clockProblem, true);
  clock.t += 3 * 3600e3;
  clock.t += 30 * 86400e3;
  assert.equal(svc.status().tests[0].access, 'expired');
  clock.t -= 30 * 86400e3;

  // linking a second computer ends this one: the next refresh wipes the downloaded tests
  const second = makeService(net);
  const code2 = JSON.parse(await (await fetch(`${BASE}/_e2e/code`)).text()).code;
  await second.svc.link(code2);
  await assert.rejects(svc.refresh(), (e) => e instanceof ApiError && e.status === 401);
  assert.equal(svc.status().linked, false);
  assert.equal(svc.status().tests.length, 0);
  assert.ok(!fs.readdirSync(vault.dir).some((f) => f.startsWith('test-') || f.startsWith('img-')));
  assert.equal(svc.history().length, 2);                                              // the history stays

  // unlink from this side
  st = await second.svc.unlink();
  assert.equal(st.linked, false);
});

test('end to end: wrong code, offline link, simulator and mix modes', async () => {
  await fetch(`${BASE}/_e2e/reset/10`);
  const net = { online: true };
  const { svc } = makeService(net);
  await assert.rejects(svc.link('AAAA-AAAA'), (e) => e instanceof ApiError && e.code === 'invalid_code');
  net.online = false;
  const code = JSON.parse(await (await fetch(`${BASE}/_e2e/code`)).text()).code;
  await assert.rejects(svc.link(code), (e) => e.code === 'offline');
  net.online = true;
  await svc.link(code);
  await svc.download(info.test_id);
  const sim = svc.startSession(info.test_id, 'simulator');
  assert.equal(sim.limitSeconds, 3600);
  assert.equal(sim.questions.length, 4);                                               // fewer questions than the exam size: all of them
  assert.deepEqual(svc.answer(sim.sessionId, sim.questions[0].id, 0), { locked: false });
  const fin = await svc.finish(sim.sessionId);
  assert.equal(fin.result.status, 'saved');
  assert.equal(fin.result.total, 4);
  assert.equal(fin.review.length, 4);
  assert.equal(svc.history()[0].type, 'simulator');
  const mix = svc.startSession(info.test_id, 'mix');
  assert.equal(mix.mode, 'mix');
});
