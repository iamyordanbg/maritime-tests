'use strict';
/* The key of the encrypted files. It is made once and kept protected by Windows (Electron safeStorage = DPAPI), so
   the files cannot be opened by copying them to another computer or user. No protection available -> no storage at all. */
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

async function loadOrCreateKey(dir, safeStorage) {
  if (!(await safeStorage.isAsyncEncryptionAvailable())) throw new Error('no_secure_storage');
  fs.mkdirSync(dir, { recursive: true });
  const file = path.join(dir, 'key.bin');
  if (fs.existsSync(file)) {
    const key = Buffer.from((await safeStorage.decryptStringAsync(fs.readFileSync(file))).result, 'base64');
    if (key.length !== 32) throw new Error('bad_key_file');
    return key;
  }
  const key = crypto.randomBytes(32);
  const tmp = `${file}.tmp`;
  fs.writeFileSync(tmp, await safeStorage.encryptStringAsync(key.toString('base64')));
  fs.renameSync(tmp, file);
  return key;
}

module.exports = { loadOrCreateKey };
