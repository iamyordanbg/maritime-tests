'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { keyPair, licenceFor, question, tmpVault } = require('./helpers');
const { verifyLicence, testAccess, advanceClock, LicenceError } = require('../src/core/licence');
const engine = require('../src/core/engine');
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

const T = { id: 5, title: 'Deck', simulator: { questions: 2, minutes: 10 }, questions: [question(1), question(2), question(3), question(4)] };
const seeded = (seed) => { let s = seed; return () => { s = (s * 16807) % 2147483647; return s / 2147483647; }; };

test('engine: practice shows the right answer, locks the first choice and hides the flags', () => {
  const s = engine.createSession(T, 'test', NOW);
  const view = engine.publicView(s);
  assert.ok(!JSON.stringify(view).includes('isCorrect'));
  assert.deepEqual(engine.answer(s, 1, 1), { locked: true, picked: 1, correct: false, correctIndex: 0 });
  assert.equal(engine.answer(s, 1, 0).picked, 1);                                          // first choice stays
  assert.throws(() => engine.answer(s, 99, 0), /bad_answer/);
  assert.throws(() => engine.answer(s, 1, 7), /bad_answer/);
});

test('engine: scoring and the pass marks match the server', () => {
  assert.deepEqual(engine.score(T.questions, { 1: 0, 2: 0, 3: 0, 4: 0 }, 'test'), { score: 4, total: 4, percent: 100, passed: true });
  assert.equal(engine.score(T.questions, { 1: 0, 2: 0, 3: 0, 4: 1 }, 'test').passed, false);   // 75 % < 90 %
  const ten = Array.from({ length: 10 }, (_, i) => question(i + 1));
  const nine = Object.fromEntries(ten.map((q, i) => [q.id, i === 0 ? 1 : 0]));
  assert.equal(engine.score(ten, nine, 'test').passed, true);                              // 90 %
  const twenty = Array.from({ length: 20 }, (_, i) => question(i + 1));
  const eighteen = Object.fromEntries(twenty.map((q, i) => [q.id, i < 2 ? 1 : 0]));
  assert.equal(engine.score(twenty, eighteen, 'simulator').passed, true);                  // 2 wrong of 20 = 10 %
  assert.equal(engine.score(twenty, { 1: 1, 2: 1, 3: 1, 4: 0 }, 'test').score, 1);
  assert.equal(engine.score([], {}, 'test').percent, 0);
});

test('engine: simulator picks the configured number, mix shuffles, results are complete', () => {
  const sim = engine.createSession(T, 'simulator', NOW, seeded(3));
  assert.equal(sim.questions.length, 2);
  assert.equal(sim.limitSeconds, 600);
  assert.deepEqual(engine.answer(sim, sim.questions[0].id, 0), { locked: false });
  const { result, review } = engine.finish(sim, NOW + 90e3);
  assert.equal(result.duration, 90);
  assert.equal(result.test_type, 'simulator');
  assert.deepEqual(result.question_ids, sim.questions.map((q) => q.id));
  assert.equal(result.taken_at, '2026-12-24T12:01:30Z');                                   // the moment of finishing
  assert.equal(result.score, 1);
  assert.equal(review.length, 2);
  assert.throws(() => engine.finish(sim, NOW), /session_finished/);
  const slow = engine.createSession(T, 'simulator', NOW, seeded(3));
  assert.equal(engine.finish(slow, NOW + 99999e3).result.duration, 600);                   // never above the limit
  const mixed = engine.createSession(T, 'mix', NOW, seeded(9));
  assert.deepEqual(mixed.questions.map((q) => q.id).sort(), [1, 2, 3, 4]);
  assert.deepEqual(engine.finish(engine.createSession(T, 'test', NOW), NOW).result.question_ids, []);
  assert.throws(() => engine.createSession({ ...T, simulator: null }, 'simulator', NOW), /no_simulator/);
  assert.throws(() => engine.createSession({ ...T, questions: [] }, 'test', NOW), /no_questions/);
  assert.throws(() => engine.createSession(T, 'x', NOW), /bad_mode/);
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
