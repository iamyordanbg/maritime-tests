'use strict';
/* Renewing the program from the website (engine.js): signature, broken files, older versions, a version that does not start. */
const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { EngineStore, installedId, newer } = require('../engine');
const { keyPair } = require('./helpers');

const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');
const keys = keyPair();
function server(version, files, k = keys) {
  const all = { 'main.js': `// ${version}`, 'src/a.js': 'a', ...files };
  const payload = JSON.stringify({ version, files: Object.entries(all).map(([p, t]) => ({ path: p, sha256: sha(t) })) });
  const s = { asked: 0, engineList: async () => ({ payload, signature: k.sign(payload) }), engineFiles: async () => { s.asked += 1; return { files: Object.fromEntries(Object.entries(all).map(([p, t]) => [p, Buffer.from(t).toString('base64')])) }; } };
  return s;
}
function installed() {
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'engine-'));
  const root = path.join(base, 'root');
  fs.mkdirSync(path.join(root, 'src'), { recursive: true }); fs.mkdirSync(path.join(root, 'renderer'));
  for (const f of ['main.js', 'preload.js', 'src/x.js', 'renderer/y.js']) fs.writeFileSync(path.join(root, f), f);
  return { root, dir: path.join(base, 'engine'), store: () => new EngineStore({ dir: path.join(base, 'engine'), root, version: '0.6.0' }) };
}

test('engine: a new version is taken once, starts next time, and is left when it does not start twice', async () => {
  const { root, store } = installed();
  let s = store();
  assert.equal(s.choose(), root);
  const v1 = server('0.6.1');
  assert.equal(await s.sync(v1, keys.publicB64), true);
  assert.equal(await s.sync(v1, keys.publicB64), true);
  assert.equal(v1.asked, 1);
  s = store(); const folder = s.choose();
  assert.equal(fs.readFileSync(path.join(folder, 'main.js'), 'utf8'), '// 0.6.1'); s.started();
  assert.equal(await s.sync(v1, keys.publicB64), false);
  assert.equal(store().choose(), folder); assert.equal(store().choose(), folder);          // two starts that never opened the window
  s = store(); assert.equal(s.choose(), root);
  assert.equal(await s.sync(v1, keys.publicB64), false);                                   // not taken again
  assert.equal(await s.sync(server('0.6.2'), keys.publicB64), true);
});

test('engine: only what the server signed, whole and not older', async () => {
  const { root, store } = installed();
  const s = store(); s.choose();
  await assert.rejects(s.sync(server('0.6.1', {}, keyPair()), keys.publicB64));
  const cut = server('0.6.1'); cut.engineFiles = async () => ({ files: {} });
  await assert.rejects(s.sync(cut, keys.publicB64), /engine_bad_file/);
  for (const bad of ['../x.js', 'src/../../x.js', 'boot.js', 'engine.js', 'app.config.json', 'src/x.exe']) await assert.rejects(s.sync(server('0.6.1', { [bad]: 'x' }), keys.publicB64), /engine_bad_list/);
  assert.equal(await s.sync(server('0.5.9'), keys.publicB64), false);
  assert.equal(store().choose(), root);
  await s.sync(server('0.6.1'), keys.publicB64);
  const folder = store().choose(); fs.appendFileSync(path.join(folder, 'src/a.js'), '!');
  assert.equal(store().choose(), root);                                                    // a changed file: the installed program
  assert.ok(newer('0.10.0', '0.9.9') > 0 && newer('1.0.0', '1.0.0') === 0);
});

test('engine: the server counts the files of the program the same way', () => {
  const { execFileSync } = require('node:child_process');
  const ROOT = path.join(__dirname, '..');
  const out = execFileSync('python3', ['-I', '-c', `import sys,json,hashlib; sys.path.insert(0, ${JSON.stringify(path.join(ROOT, '..'))})
from app.services import desktop_engine as e
print(json.dumps({p: hashlib.sha256(b).hexdigest() for p, b in e._files().items()}))`], { encoding: 'utf8' });
  const list = Object.entries(JSON.parse(out.trim().split('\n').pop())).map(([p, h]) => ({ path: p, sha256: h }));
  assert.equal(require('../engine').idOf(list), installedId(ROOT));
  assert.equal(require('../src/version.json').version, require('../package.json').version);
  const payload = JSON.stringify({ version: require('../src/version.json').version, files: list });
  assert.ok(require('../engine').readList({ payload, signature: keys.sign(payload) }, keys.publicB64));          // every name is one the program accepts
});
