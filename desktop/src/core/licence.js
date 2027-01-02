'use strict';
/*
 * Licence check done on the computer. The server signs (Ed25519) a text that lists every test the account may keep
 * offline, with its end date and the attempts left. The program pins the server's public key when it is linked, so
 * a changed file or an edited date no longer verifies. A clock set back is noticed with the highest time ever seen.
 */
const crypto = require('node:crypto');

const SPKI_PREFIX = Buffer.from('302a300506032b6570032100', 'hex');   // DER header of an Ed25519 public key
const CLOCK_TOLERANCE_MS = 10 * 60 * 1000;

class LicenceError extends Error {
  constructor(code) { super(code); this.code = code; }
}

function publicKeyObject(publicKeyB64) {
  const raw = Buffer.from(String(publicKeyB64 || ''), 'base64');
  if (raw.length !== 32) throw new LicenceError('bad_public_key');
  return crypto.createPublicKey({ key: Buffer.concat([SPKI_PREFIX, raw]), format: 'der', type: 'spki' });
}

/** The text of { payload, signature } when the server signed it, otherwise a LicenceError. */
function verifyText(signed, publicKeyB64) {
  if (!signed || typeof signed.payload !== 'string' || typeof signed.signature !== 'string') throw new LicenceError('bad_licence');
  const ok = crypto.verify(null, Buffer.from(signed.payload), publicKeyObject(publicKeyB64), Buffer.from(signed.signature, 'base64'));
  if (!ok) throw new LicenceError('bad_signature');
  return signed.payload;
}

/** The parsed licence when the signature is right, otherwise a LicenceError. */
function verifyLicence(licence, publicKeyB64) {
  const parsed = JSON.parse(verifyText(licence, publicKeyB64));
  if (!parsed || !Array.isArray(parsed.tests)) throw new LicenceError('bad_licence');
  return parsed;
}

/** The latest moment this computer has certainly lived through: protects against setting the clock back. */
function advanceClock(maxSeenMs, nowMs, parsedLicence) {
  const issued = parsedLicence && parsedLicence.issued_at ? Date.parse(parsedLicence.issued_at) : 0;
  return Math.max(maxSeenMs || 0, nowMs, issued || 0);
}

/**
 * May this test be used now?  -> { ok, reason, entry, attemptsLeft }
 * reason: no_licence | clock | not_licensed | expired | check_needed | no_attempts
 * checkUntilMs = until when the program may work without asking the server (0 = it must ask now).
 * pendingForTest = finished offline tests not yet confirmed by the server (they already used attempts).
 */
function testAccess(parsedLicence, testId, nowMs, maxSeenMs, pendingForTest, checkUntilMs) {
  if (!parsedLicence) return { ok: false, reason: 'no_licence', entry: null, attemptsLeft: 0 };
  const entry = parsedLicence.tests.find((t) => t.id === testId) || null;
  if (!entry) return { ok: false, reason: 'not_licensed', entry: null, attemptsLeft: 0 };
  const attemptsLeft = Math.max(0, entry.attempts_left - (pendingForTest || 0));
  if ((maxSeenMs || 0) - nowMs > CLOCK_TOLERANCE_MS) return { ok: false, reason: 'clock', entry, attemptsLeft };
  if (nowMs > Date.parse(entry.valid_until)) return { ok: false, reason: 'expired', entry, attemptsLeft };
  if (nowMs > checkUntilMs) return { ok: false, reason: 'check_needed', entry, attemptsLeft };
  if (attemptsLeft <= 0) return { ok: false, reason: 'no_attempts', entry, attemptsLeft };
  return { ok: true, reason: '', entry, attemptsLeft };
}

module.exports = { LicenceError, verifyText, verifyLicence, advanceClock, testAccess, CLOCK_TOLERANCE_MS };
