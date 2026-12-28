'use strict';
/*
 * The program itself (main.js, preload.js, src, renderer) can be renewed from the website with a refresh, without a new
 * installer. Here is what does not change with it: the store of the downloaded version and its checks.
 * The server signs the list of files (Ed25519, the key pinned when the computer was linked); every file is checked at every
 * start. A version that does not start twice is left out and the installed one is used.
 */
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const { verifyText } = require('./src/core/licence');

const PATH_RE = /^(main\.js|preload\.js|(src|renderer)\/[\w./-]+\.(js|json|html|css|png|webp|svg|jpg|woff2))$/;
const MAX_FILES = 200;
const MAX_TOTAL = 10 * 1024 * 1024;
const TRIES = 2;
const sha = (buf) => crypto.createHash('sha256').update(buf).digest('hex');
const idOf = (files) => sha([...files].sort((a, b) => (a.path < b.path ? -1 : 1)).map((f) => `${f.path}:${f.sha256}\n`).join(''));
const newer = (a, b) => a.split('.').map(Number).reduce((r, n, i) => r || n - Number(b.split('.')[i]), 0);          // > 0: a is newer than b

/** The signed list, checked. Throws when anything in it is not as it should be. */
function readList(signed, publicKey) {
  const list = JSON.parse(verifyText(signed, publicKey));
  const names = new Set(list.files.map((f) => f.path));
  if (!/^\d+\.\d+\.\d+$/.test(list.version) || !list.files.length || list.files.length > MAX_FILES || names.size !== list.files.length || !names.has('main.js')) throw new Error('engine_bad_list');
  for (const f of list.files) if (!PATH_RE.test(f.path) || f.path.includes('..') || !/^[0-9a-f]{64}$/.test(f.sha256)) throw new Error('engine_bad_list');
  return { version: list.version, files: list.files, id: idOf(list.files) };
}

function installedId(root) {
  const files = ['main.js', 'preload.js'];
  const walk = (rel) => { for (const e of fs.readdirSync(path.join(root, rel), { withFileTypes: true })) { const p = `${rel}/${e.name}`; if (e.isDirectory()) walk(p); else files.push(p); } };
  walk('src'); walk('renderer');
  return idOf(files.map((p) => ({ path: p, sha256: sha(fs.readFileSync(path.join(root, p))) })));
}

class EngineStore {
  /** dir = folder for downloaded versions; root and version = the installed program. */
  constructor({ dir, root, version }) { Object.assign(this, { dir, root, version, running: null }); }

  _file(name) { return path.join(this.dir, name); }
  _read(name) { try { return JSON.parse(fs.readFileSync(this._file(name), 'utf8')); } catch (err) { return null; } }
  _write(name, value) { fs.mkdirSync(this.dir, { recursive: true }); fs.writeFileSync(this._file(`${name}.part`), JSON.stringify(value)); fs.renameSync(this._file(`${name}.part`), this._file(name)); }
  _drop(name) { fs.rmSync(this._file(name), { force: true }); }

  /** The folder to start from: the downloaded version when it is whole, signed, not older and not broken; else the installed one. */
  choose() {
    const cur = this._read('current.json');
    let list = null;
    try {
      list = readList(cur.signed, cur.publicKey);
      const folder = this._file(list.id);
      if (newer(list.version, this.version) < 0) throw new Error('older');
      if (this._read('bad.json')?.id === list.id) throw new Error('bad');
      for (const f of list.files) if (sha(fs.readFileSync(path.join(folder, f.path))) !== f.sha256) throw new Error('changed');
      const trying = this._read('trying.json');
      const n = trying && trying.id === list.id ? trying.n : 0;
      if (n >= TRIES) { this.reject(list.id); throw new Error('bad'); }
      this._write('trying.json', { id: list.id, n: n + 1 });
      this.running = list.id;
      return folder;
    } catch (err) {
      this.running = installedId(this.root);
      return this.root;
    }
  }

  /** The window opened: this version works. */
  started() { this._drop('trying.json'); }
  reject(id) { this._write('bad.json', { id }); this._drop('trying.json'); }

  /** Asks the server for its version. true = another one is ready for the next start. api = { engineList(), engineFiles() } */
  async sync(api, publicKey) {
    const signed = await api.engineList();
    const list = readList(signed, publicKey);
    if (newer(list.version, this.version) < 0 || this._read('bad.json')?.id === list.id) return false;
    const folder = this._file(list.id);
    if (list.id === this.running) {                    // nothing new; a version that was waiting for the next start was taken back
      if (fs.existsSync(folder)) this._write('current.json', { id: list.id, signed, publicKey }); else this._drop('current.json');
      return false;
    }
    if (this._read('current.json')?.id !== list.id) {
      const { files } = await api.engineFiles();
      const bytes = list.files.map((f) => {
        const buf = Buffer.from(String(files[f.path] || ''), 'base64');
        if (sha(buf) !== f.sha256) throw new Error('engine_bad_file');
        return [f.path, buf];
      });
      if (bytes.reduce((n, [, b]) => n + b.length, 0) > MAX_TOTAL) throw new Error('engine_too_big');
      fs.rmSync(folder, { recursive: true, force: true });
      for (const [rel, buf] of bytes) { fs.mkdirSync(path.dirname(path.join(folder, rel)), { recursive: true }); fs.writeFileSync(path.join(folder, rel), buf); }
      this._write('current.json', { id: list.id, signed, publicKey });
      for (const e of fs.readdirSync(this.dir, { withFileTypes: true })) if (e.isDirectory() && e.name !== list.id && e.name !== this.running) fs.rmSync(this._file(e.name), { recursive: true, force: true });
    }
    return true;
  }
}

module.exports = { EngineStore, readList, installedId, idOf, newer };
