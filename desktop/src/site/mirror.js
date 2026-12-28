'use strict';
/*
 * A copy of the website's templates, CSS and JavaScript on this computer, for the time without internet. The list with the
 * sha256 of every file comes from /api/desktop/site/manifest; only what changed is downloaded, and nothing is replaced
 * until everything has arrived whole.
 */
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const EXT = new Set(['.html', '.css', '.js', '.woff2', '.woff', '.svg', '.png', '.jpg', '.jpeg', '.webp', '.ico']);
const MAX_FILE = 5 * 1024 * 1024;
const MAX_FILES = 1000;
const MARK = 'manifest.json';
const PARALLEL = 6;

const sha = (buf) => crypto.createHash('sha256').update(buf).digest('hex');

function safeRel(rel) {
  if (typeof rel !== 'string' || !/^(templates|static)\/[\w./ -]+$/.test(rel) || rel.length > 200) return null;
  if (path.posix.normalize(rel) !== rel || rel.includes('..') || !EXT.has(path.posix.extname(rel).toLowerCase())) return null;
  return rel;
}

/** The list of the complete copy in dir, or null. */
function readMirror(dir) {
  try {
    const list = JSON.parse(fs.readFileSync(path.join(dir, MARK), 'utf8'));
    return { version: list.version, versions: Object.fromEntries(list.files.filter((f) => f.path.startsWith('static/')).map((f) => [f.path.slice(7), f.v])) };
  } catch (err) { return null; }
}

function mirrorFile(dir, rel) {
  const ok = safeRel(rel);
  if (!ok) return null;
  try { return fs.readFileSync(path.join(dir, ...ok.split('/'))); } catch (err) { return null; }
}

/** api = { siteManifest(), siteFile(path) -> Buffer }. Returns the number of changed files. */
async function syncMirror({ api, dir, onProgress = () => {} }) {
  const list = await api.siteManifest();
  if (!list || !Array.isArray(list.files) || !list.files.length || list.files.length > MAX_FILES) throw new Error('site_bad_manifest');
  const wanted = new Map();
  for (const f of list.files) {
    if (!safeRel(f.path) || !/^[0-9a-f]{64}$/.test(f.sha256) || !(f.size >= 0 && f.size <= MAX_FILE)) throw new Error('site_bad_manifest');
    wanted.set(f.path, f.sha256);
  }
  const target = (rel) => path.join(dir, ...rel.split('/'));
  const todo = [...wanted].filter(([rel, want]) => { try { return sha(fs.readFileSync(target(rel))) !== want; } catch (err) { return true; } });
  const fresh = [];
  let next = 0;
  const worker = async () => {
    while (next < todo.length) {
      const [rel, want] = todo[next++];
      const buf = await api.siteFile(rel);
      if (sha(buf) !== want) throw new Error('site_bad_file');
      fresh.push([rel, buf]);
      onProgress(fresh.length, todo.length);
    }
  };
  await Promise.all(Array.from({ length: Math.min(PARALLEL, todo.length) }, worker));
  for (const [rel, buf] of fresh) {
    fs.mkdirSync(path.dirname(target(rel)), { recursive: true });
    fs.writeFileSync(`${target(rel)}.part`, buf);
    fs.renameSync(`${target(rel)}.part`, target(rel));
  }
  const walk = (d, base) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name), `${base}${e.name}/`) : [base + e.name]));
  for (const rel of walk(dir, '')) if (rel !== MARK && !wanted.has(rel)) { try { fs.unlinkSync(target(rel)); } catch (err) { /* in use: next time */ } }
  fs.writeFileSync(path.join(dir, MARK), JSON.stringify({ version: list.version, files: list.files.map((f) => ({ path: f.path, v: f.v })) }));
  return fresh.length;
}

module.exports = { syncMirror, readMirror, mirrorFile, safeRel };
