'use strict';
/*
 * Encrypted files on the computer: AES-256-GCM with a random key (the key itself is protected by Windows through
 * Electron safeStorage, see src/main/keystore.js). A file is  0x01 | iv(12) | tag(16) | ciphertext.
 * Writes go to a temporary file first and are renamed, so a power cut never leaves a half-written file.
 */
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const VERSION = 1;
const NAME_RE = /^[A-Za-z0-9._-]+$/;

function seal(key, plain) {
  const iv = crypto.randomBytes(12);
  const cipher = crypto.createCipheriv('aes-256-gcm', key, iv);
  const body = Buffer.concat([cipher.update(plain), cipher.final()]);
  return Buffer.concat([Buffer.from([VERSION]), iv, cipher.getAuthTag(), body]);
}

function open(key, sealed) {
  if (!Buffer.isBuffer(sealed) || sealed.length < 29 || sealed[0] !== VERSION) throw new Error('bad_vault_file');
  const decipher = crypto.createDecipheriv('aes-256-gcm', key, sealed.subarray(1, 13));
  decipher.setAuthTag(sealed.subarray(13, 29));
  return Buffer.concat([decipher.update(sealed.subarray(29)), decipher.final()]);
}

class Vault {
  constructor(dir, key) {
    if (!Buffer.isBuffer(key) || key.length !== 32) throw new Error('bad_key');
    this.dir = dir;
    this.key = key;
    fs.mkdirSync(dir, { recursive: true });
  }

  _file(name) {
    if (!NAME_RE.test(name) || name === '.' || name === '..') throw new Error('bad_name');
    return path.join(this.dir, name);
  }

  writeBin(name, buf) {
    const file = this._file(name);
    const tmp = `${file}.tmp`;
    fs.writeFileSync(tmp, seal(this.key, buf));
    fs.renameSync(tmp, file);
  }

  readBin(name) {
    const file = this._file(name);
    return fs.existsSync(file) ? open(this.key, fs.readFileSync(file)) : null;
  }

  writeJson(name, value) { this.writeBin(name, Buffer.from(JSON.stringify(value), 'utf8')); }

  readJson(name) {
    const buf = this.readBin(name);
    return buf === null ? null : JSON.parse(buf.toString('utf8'));
  }

  has(name) { return fs.existsSync(this._file(name)); }

  remove(name) { fs.rmSync(this._file(name), { force: true }); }

  list(prefix) { return fs.readdirSync(this.dir).filter((n) => n.startsWith(prefix) && !n.endsWith('.tmp')); }
}

module.exports = { Vault, seal, open };
