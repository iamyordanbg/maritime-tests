'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { keyPair, licenceFor, question, tmpVault } = require('./helpers');
const { verifyLicence, testAccess, advanceClock, LicenceError } = require('../src/core/licence');
const exam = require('../src/core/exam');
const { Vault, seal, open } = require('../src/core/vault');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const ENTRY = { id: 5, version: 'v1', valid_until: '2026-12-31T00:00:00Z', attempts_left: 2, plan: 'basic' };
const NOW = Date.parse('2026-12-24T12:00:00Z');

test('licence: a signed licence verifies and a changed one does not', () => {
  const keys = keyPair();
  const lic = licenceFor(keys, [ENTRY]);
  assert.equal(verifyLicence(lic, keys.publicB64).tests[0].id, 5);
  const forged = { ...lic, payload: lic.payload.replace('"attempts_left":2', '"attempts_left":99') };
  assert.throws(() => verifyLicence(forged, keys.publicB64), (e) => e instanceof LicenceError && e.code === 'bad_signature');
  assert.throws(() => verifyLicence(lic, keyPair().publicB64), LicenceError);        // another server key
  assert.throws(() => verifyLicence(lic, 'AAAA'), LicenceError);
  assert.throws(() => verifyLicence(null, keys.publicB64), LicenceError);
});

test('licence: expiry, attempts, unknown test, clock set back', () => {
  const parsed = { tests: [ENTRY], issued_at: '2026-12-24T10:00:00Z' };
  assert.equal(testAccess(parsed, 5, NOW, NOW, 0).ok, true);
  assert.equal(testAccess(parsed, 6, NOW, NOW, 0).reason, 'not_licensed');
  assert.equal(testAccess(null, 5, NOW, NOW, 0).reason, 'no_licence');
  assert.equal(testAccess(parsed, 5, Date.parse('2027-01-01T00:00:00Z'), NOW, 0).reason, 'expired');
  assert.equal(testAccess(parsed, 5, NOW, NOW, 2).reason, 'no_attempts');
  assert.equal(testAccess(parsed, 5, NOW, NOW, 1).attemptsLeft, 1);
  assert.equal(testAccess(parsed, 5, NOW - 3 * 3600e3, NOW, 0).reason, 'clock');          // set back 3 hours
  assert.equal(testAccess(parsed, 5, NOW - 60e3, NOW, 0).ok, true);                         // a minute of drift is fine
  assert.equal(advanceClock(NOW, NOW - 1000, parsed), NOW);
  assert.equal(advanceClock(0, 0, { issued_at: '2026-12-24T10:00:00Z' }), Date.parse('2026-12-24T10:00:00Z'));
});

test('vault: round trip, wrong key, tampering, names', () => {
  const { dir, vault } = tmpVault();
  vault.writeJson('a.bin', { x: 1 });
  assert.deepEqual(vault.readJson('a.bin'), { x: 1 });
  assert.equal(vault.readJson('missing.bin'), null);
  assert.ok(!fs.readFileSync(path.join(dir, 'a.bin')).includes('"x"'));                    // not plain text
  assert.throws(() => new Vault(dir, crypto.randomBytes(32)).readJson('a.bin'));           // another key
  const file = path.join(dir, 'a.bin');
  const raw = fs.readFileSync(file); raw[raw.length - 1] ^= 1; fs.writeFileSync(file, raw);
  assert.throws(() => vault.readJson('a.bin'));                                            // changed byte
  for (const bad of ['../x', 'a/b', '', '..', 'a b']) assert.throws(() => vault.writeBin(bad, Buffer.from('x')), /bad_name/);
  assert.deepEqual(vault.list('a'), ['a.bin']);
  assert.throws(() => open(crypto.randomBytes(32), seal(crypto.randomBytes(32), Buffer.from('x'))));
  assert.throws(() => new Vault(dir, Buffer.alloc(5)), /bad_key/);
  vault.remove('a.bin');
  assert.equal(vault.has('a.bin'), false);
});

const seeded = (seed) => { let s = seed; return () => { s = (s * 16807) % 2147483647; return s / 2147483647; }; };
const many = (n) => Array.from({ length: n }, (_, i) => question(i + 1));                    // option 0 is the right one

test('exam: scoring and the pass marks match the server', () => {
  const four = many(4);
  assert.deepEqual(exam.score(four, { 1: 0, 2: 0, 3: 0, 4: 0 }, 'test'), { score: 4, total: 4, percent: 100, passed: true });
  assert.equal(exam.score(four, { 1: 0, 2: 0, 3: 0, 4: 1 }, 'test').passed, false);          // 75 % < 90 %
  assert.equal(exam.score(many(3), { 1: 0, 2: 0 }, 'test').percent, 66.7);
  assert.equal(exam.score(many(10), Object.fromEntries(many(10).map((q, i) => [q.id, i ? 0 : 1])), 'test').passed, true);
  assert.equal(exam.score(many(25), Object.fromEntries(many(25).map((q, i) => [q.id, i < 2 ? 1 : 0])), 'simulator').passed, true);    // round(2.5) is 2 in Python
  assert.equal(exam.score(many(25), Object.fromEntries(many(25).map((q, i) => [q.id, i < 3 ? 1 : 0])), 'simulator').passed, false);
  assert.equal(exam.score([], {}, 'test').percent, 0);
});

test('exam: mistakes come from the last two runs; the simulator takes unseen questions first', () => {
  assert.equal(exam.mistakeIds(many(4), [{ answers: {} }]), null);
  const wrong = exam.mistakeIds(many(4), [{ answers: { 1: 0, 2: 1 } }, { answers: { 1: 1, 3: 0 } }, { answers: { 4: 1 } }]);
  assert.deepEqual([...wrong].sort(), ['1', '2']);
  const seen = exam.seenCounts([{ question_ids: [1, 2, 3, 4, 5, 6] }]);
  const picked = exam.pickQuestions(many(10), 4, seen, seeded(5)).map((q) => q.id);
  assert.deepEqual(picked.sort((a, b) => a - b), [7, 8, 9, 10]);
  assert.equal(new Set(exam.pickQuestions(many(100), 60, new Map(), seeded(7)).map((q) => q.id)).size, 60);
});

test('offline copy: only files of the website, each checked against its hash', async () => {
  const { syncMirror, safeRel, readMirror, mirrorFile } = require('../src/site/mirror');
  for (const bad of ['templates/../x.html', '/static/a.js', 'static/a.exe', 'other/a.js', 'static//a.js', 'static\\a.js', '']) assert.equal(safeRel(bad), null, bad);
  const { dir } = tmpVault();
  const files = { 'static/a.js': 'one', 'templates/user/t.html': 'two' };
  const sha = (x) => crypto.createHash('sha256').update(x).digest('hex');
  const list = () => ({ version: 'v', files: Object.entries(files).map(([p, b]) => ({ path: p, size: b.length, sha256: sha(b), v: 7 })) });
  const api = { siteManifest: async () => list(), siteFile: async (p) => Buffer.from(files[p]) };
  assert.equal(await syncMirror({ api, dir }), 2);
  assert.equal(await syncMirror({ api, dir }), 0);
  assert.deepEqual(readMirror(dir).versions, { 'a.js': 7 });
  delete files['static/a.js']; files['templates/user/t.html'] = 'three';
  await assert.rejects(syncMirror({ api: { ...api, siteFile: async () => Buffer.from('changed on the way') }, dir }), /site_bad_file/);
  assert.equal(mirrorFile(dir, 'templates/user/t.html').toString(), 'two');                   // the old copy stays whole
  await syncMirror({ api, dir });
  assert.equal(mirrorFile(dir, 'static/a.js'), null);
  assert.equal(mirrorFile(dir, 'templates/user/t.html').toString(), 'three');
});

test('link url: only a well-formed maradtest://link?key=... is accepted', () => {
  const { parseLinkUrl, findLinkArg } = require('../src/core/linkurl');
  const key = 'ABCDEFGHJKLMNPQRST23';
  assert.equal(parseLinkUrl('maradtest://link?key=' + key), key);
  assert.equal(parseLinkUrl('MARADTEST://link?key=' + key), key);
  for (const bad of ['', null, 'maradtest://link', 'maradtest://link?key=short', 'maradtest://other?key=' + key, 'https://x.test/?key=' + key,
    'maradtest://link?key=' + key + '%20x', 'maradtest://link?key=' + 'A'.repeat(41), 'maradtest://link?key=<script>aaaaaaaaaaaaaaaa']) {
    assert.equal(parseLinkUrl(bad), null, String(bad));
  }
  assert.equal(findLinkArg(['C:\\app.exe', '--flag', 'maradtest://link?key=' + key]), 'maradtest://link?key=' + key);
  assert.equal(findLinkArg(['C:\\app.exe']), null);
});
