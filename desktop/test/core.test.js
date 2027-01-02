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
const UNTIL = NOW + 30 * 86400e3;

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
  assert.equal(testAccess(parsed, 5, NOW, NOW, 0, UNTIL).ok, true);
  assert.equal(testAccess(parsed, 6, NOW, NOW, 0, UNTIL).reason, 'not_licensed');
  assert.equal(testAccess(null, 5, NOW, NOW, 0, UNTIL).reason, 'no_licence');
  assert.equal(testAccess(parsed, 5, Date.parse('2027-01-01T00:00:00Z'), NOW, 0, UNTIL).reason, 'expired');
  assert.equal(testAccess(parsed, 5, NOW, NOW, 2, UNTIL).reason, 'no_attempts');
  assert.equal(testAccess(parsed, 5, NOW, NOW, 1, UNTIL).attemptsLeft, 1);
  assert.equal(testAccess(parsed, 5, NOW - 3 * 3600e3, NOW, 0, UNTIL).reason, 'clock');          // set back 3 hours
  assert.equal(testAccess(parsed, 5, NOW - 60e3, NOW, 0, UNTIL).ok, true);                         // a minute of drift is fine
  assert.equal(testAccess(parsed, 5, NOW, NOW, 0, NOW - 1).reason, 'check_needed');
  assert.equal(testAccess(parsed, 5, NOW, NOW, 0, 0).reason, 'check_needed');               // a licence without a date has to be asked for again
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

test('machine: the id of the maker is read from the raw SMBIOS table', () => {
  const { uuidFromSmbios } = require('../src/main/machine');
  const bios = Buffer.concat([Buffer.from([0, 0x18, 0, 0]), Buffer.alloc(0x14), Buffer.from('Vendor\0V1\0\0', 'latin1')]);
  const id = Buffer.from('33221100554477668899aabbccddeeff', 'hex');
  const system = Buffer.concat([Buffer.from([1, 0x1b, 1, 0, 1, 2, 3, 4]), id, Buffer.from([6, 0, 0]), Buffer.from('Maker\0\0', 'latin1')]);
  assert.equal(uuidFromSmbios(Buffer.concat([Buffer.alloc(8), bios, system])), '00112233-4455-6677-8899-aabbccddeeff');
  assert.equal(uuidFromSmbios(Buffer.concat([Buffer.alloc(8), bios])), null);
  assert.equal(uuidFromSmbios(Buffer.alloc(0)), null);
});

test('unfinished tests: kept for each kind, encrypted, gone with the link and when finished', () => {
  const { AppService } = require('../src/core/service');
  const { dir, vault } = tmpVault();
  const keys = keyPair();
  const make = () => new AppService({ vault, hostLabel: 'PC', clock: () => NOW, machineHash: async () => 'a', apiFactory: () => ({}) });
  let svc = make();
  svc.state.publicKey = keys.publicB64; svc.state.licence = licenceFor(keys, [ENTRY]); svc.state.manifest = [{ id: 5, title: 'Deck' }]; svc.state.tests = { 5: { version: 'v1' } }; svc._save();
  const p = { question_ids: [3, 1, 2], answers: { 3: 0, 1: 2, 2: 'x' }, at: 1, seconds: 40, shuffled: true };
  assert.equal(svc.saveProgress(5, 'mix', p), true);
  assert.equal(svc.saveProgress(5, 'other', p), false);
  assert.equal(svc.saveProgress(9, 'mix', p), false);                                      // not a test of this computer
  svc = make();                                                                              // the program was closed
  assert.deepEqual(svc.progressOf(5, 'mix').answers, { 1: 2, 3: 0 });
  assert.deepEqual(svc.progressOf(5, 'mix').question_ids, [3, 1, 2]);
  assert.equal(svc.progressOf(5, 'test'), null);
  assert.deepEqual(svc.unfinished().map((x) => [x.title, x.type, x.seconds]), [['Deck', 'mix', 40]]);
  assert.ok(!fs.readFileSync(path.join(dir, 'progress.bin')).includes('question_ids'));
  svc.dropProgress(5, 'mix'); assert.deepEqual(svc.unfinished(), []);
  // a copy of the test from before the server told whose rules it follows: the list of the server says it, so the page is never the old one
  svc.vault.writeJson(svc._testFile(5), { id: 5, title: 'Old', questions: [question(1)] });
  svc.state.manifest = svc.state.manifest.map((e) => ({ ...e, administration: 'BG' }));
  assert.deepEqual([svc.test(5).administration, svc.test(5).title], ['BG', 'Deck']);
  // All Mistakes kept by 0.6.7, before its Test and Mix were told apart: goes on as the right one
  svc.vault.writeJson('progress.bin', { '5:all_mistakes': { ...p, test_id: 5, type: 'all_mistakes', shuffled: true, saved_at: '2026-12-28T10:00:00Z' } });
  assert.equal(svc.progressOf(5, 'all_mistakes'), null); assert.equal(svc.progressOf(5, 'all_mistakes_mix').type, 'all_mistakes_mix');
  assert.deepEqual(svc.unfinished().map((x) => x.type), ['all_mistakes_mix']);          // Home shows it
  svc.dropProgress(5, 'all_mistakes_mix'); assert.deepEqual(svc.unfinished(), []);
  // the same list in the account
  svc.state.progressDropped = {};
  svc.saveProgress(5, 'mix', p); const [mine] = svc.progressToSend().save;
  const there = { test_id: 5, type: 'mix', question_ids: [3, 1, 2], answers: { 1: 2 }, at: 1, seconds: 9, shuffled: true, saved_at: '2026-12-29T10:00:00' };
  svc.mergeProgress([there]); assert.equal(svc.progressToSend().save.length, 1);                      // not sent yet: what is here stays
  svc.progressSent(5, 'mix', mine.saved_at, there.saved_at); assert.equal(svc.progressToSend().save.length, 0);
  svc.mergeProgress([{ ...there, answers: { 1: 2, 2: 1 }, saved_at: '2026-12-29T11:00:00' }]); assert.deepEqual(svc.progressOf(5, 'mix').answers, { 1: 2, 2: 1 });          // went on on the phone
  svc.mergeProgress([{ ...there, test_id: 77, type: 'test' }]); assert.deepEqual(svc.unfinished(), []);          // finished there; a test that is not on this computer
  svc.saveProgress(5, 'mix', p); svc.dropProgress(5, 'mix'); assert.deepEqual(svc.progressToSend(), { save: [], drop: ['5:mix'] });
  svc.mergeProgress([there]); assert.equal(svc.progressOf(5, 'mix'), null);                            // started again here: the old one does not come back
  svc.saveProgress(5, 'mix', p); assert.deepEqual(svc.progressToSend().drop, []); svc.dropProgress(5, 'mix');
  svc.saveProgress(5, 'simulator', p); svc._wipeLink(); assert.equal(make().progressOf(5, 'simulator'), null);
});

test('exam: a run in which the correct answers were shown is not counted in the scale of Home', () => {
  const run = (percent, revealed) => ({ test_type: 'test', percent, revealed });
  assert.deepEqual(exam.scaleOf([run(100, true), run(60, false)]), { percent: 60, level: 'low' });
  assert.equal(exam.scaleOf([run(100, true)]), null);
});
