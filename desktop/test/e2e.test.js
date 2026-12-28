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
const { score } = require('../src/core/exam');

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

/** A finished run with every answer right, as src/site/offline.js records it. */
function solve(svc, type) {
  const { questions } = svc.test(info.test_id);
  const answers = Object.fromEntries(questions.map((q) => [String(q.id), 0]));
  return svc.recordRun(info.test_id, { answers, question_ids: questions.map((q) => q.id), test_type: type, duration: 30, ...score(questions, answers, type) });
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
  const q1 = svc.test(info.test_id).questions.find((q) => q.id === 1);
  const ref = q1.image.match(/^\/qimage\/local\/\d+\/([a-f0-9]{32})$/)[1];
  assert.equal(svc.getImage(info.test_id, ref).type, 'image/png');
  assert.equal(svc.getImage(info.test_id, 'f'.repeat(32)), null);
  assert.equal(svc.getImage(info.test_id, '../../x'), null);

  // the data on disk is encrypted: no question text in any file
  const files = fs.readdirSync(vault.dir);
  assert.ok(files.length >= 3);
  for (const f of files) assert.ok(!fs.readFileSync(path.join(vault.dir, f)).includes('Question 1'));

  // offline: two attempts, the third is refused locally; results wait
  net.online = false;
  for (let i = 0; i < 2; i++) {
    assert.equal(svc.accessProblem(info.test_id), '');
    assert.equal(solve(svc, 'test').status, 'pending');
    clock.t += 200e3;
  }
  assert.equal(svc.accessProblem(info.test_id), 'no_attempts');
  assert.equal(svc.status().pending, 2);

  // back online: sent once, confirmed by the server
  net.online = true;
  st = await svc.refresh();
  assert.equal(st.pending, 0);
  assert.deepEqual(svc.state.results.map((h) => h.status), ['saved', 'saved']);
  assert.equal(st.tests[0].attemptsLeft, 0);
  assert.deepEqual(await svc.syncResults(), { sent: 0 });                            // nothing is sent twice

  // a changed licence file is not trusted
  const real = svc.state.licence;
  svc.state.licence = { ...real, payload: real.payload.replace('"attempts_left":0', '"attempts_left":50') };
  assert.equal(svc.status().licenceOk, false);
  assert.equal(svc.accessProblem(info.test_id), 'no_licence');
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
  assert.equal(svc.state.results.length, 2);                                              // the history stays

  // unlink from this side
  st = await second.svc.unlink();
  assert.equal(st.linked, false);
});

test('end to end: wrong code, offline link, simulator', async () => {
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
  const run = solve(svc, 'simulator');
  await svc.syncResults();
  assert.equal(svc.state.results[0].status, 'saved');
  assert.ok(svc.state.results[0].server_result_id > 0);
  assert.equal(run.percent, 100);
});
