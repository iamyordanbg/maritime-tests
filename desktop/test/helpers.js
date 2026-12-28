'use strict';
const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { Vault } = require('../src/core/vault');

function tmpVault() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'maradtest-'));
  return { dir, vault: new Vault(dir, crypto.randomBytes(32)) };
}

/** A fake server key pair: the public key in the format of the API (base64 of the 32 raw bytes). */
function keyPair() {
  const { publicKey, privateKey } = crypto.generateKeyPairSync('ed25519');
  const raw = publicKey.export({ format: 'der', type: 'spki' }).subarray(-32);
  return { publicB64: raw.toString('base64'), sign: (text) => crypto.sign(null, Buffer.from(text), privateKey).toString('base64') };
}

function licenceFor(keys, tests, userId = 7, issuedAt = '2026-12-24T10:00:00Z') {
  const payload = JSON.stringify({ v: 1, user_id: userId, device_id: 1, issued_at: issuedAt, check_by: '2027-01-23T10:00:00Z', check_days: 30, warn_days: 10, tests });
  return { payload, signature: keys.sign(payload) };
}

const question = (id) => ({
  id, question: `Q${id}`, options: [{ letter: 'A', text: 'right', isCorrect: true }, { letter: 'B', text: 'wrong', isCorrect: false }],
});

module.exports = { tmpVault, keyPair, licenceFor, question };
