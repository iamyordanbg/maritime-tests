'use strict';
/*
 * The brain of the program, free of Electron so it can be tested: linking, licence, downloads, running tests offline
 * and sending the results. main.js only connects it to the window. All files go through the encrypted Vault.
 */
const crypto = require('node:crypto');
const engine = require('./engine');
const { verifyLicence, advanceClock, testAccess } = require('./licence');

const STATE_FILE = 'state.bin';
const IMAGE_REF_RE = /^[a-f0-9]{32}$/;
const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/gif', 'image/webp'];
const MAX_SAVED_RESULTS = 500;      // finished results kept for the History screen (unsent ones are never dropped)
const DOWNLOAD_PARALLEL = 4;

const emptyState = () => ({ token: null, publicKey: null, label: null, licence: null, manifest: [], tests: {}, maxSeen: 0, results: [], lang: null });

class AppService {
  constructor({ vault, apiFactory, clock = () => Date.now(), hostLabel, rng = Math.random }) {
    this.vault = vault;
    this.clock = clock;
    this.hostLabel = hostLabel;
    this.rng = rng;
    this.sessions = new Map();
    this.state = Object.assign(emptyState(), vault.readJson(STATE_FILE) || {});
    this.api = apiFactory(() => this.state.token);
  }

  // ---- storage helpers -------------------------------------------------
  _save() { this.vault.writeJson(STATE_FILE, this.state); }
  _testFile(id) { return `test-${Number(id)}.bin`; }
  _imagePrefix(id) { return `img-${Number(id)}-`; }

  _parsedLicence() {
    if (!this.state.licence || !this.state.publicKey) return null;
    try { return verifyLicence(this.state.licence, this.state.publicKey); } catch (err) { return null; }
  }

  _pending(testId) {
    return this.state.results.filter((r) => r.status === 'pending' && (testId === undefined || r.test_id === testId)).length;
  }

  _touchClock() {
    this.state.maxSeen = advanceClock(this.state.maxSeen, this.clock(), this._parsedLicence());
  }

  _access(testId) {
    return testAccess(this._parsedLicence(), testId, this.clock(), this.state.maxSeen, this._pending(testId));
  }

  _purgeTest(id) {
    this.vault.remove(this._testFile(id));
    for (const name of this.vault.list(this._imagePrefix(id))) this.vault.remove(name);
    delete this.state.tests[id];
  }

  _wipeLink() {
    for (const id of Object.keys(this.state.tests)) this._purgeTest(id);
    Object.assign(this.state, { token: null, publicKey: null, label: null, licence: null, manifest: [], tests: {} });
    this._save();
  }

  async _guard(promise) {
    try { return await promise; } catch (err) {
      if (err && err.status === 401) { this._wipeLink(); }      // unlinked on the website, or the account was deleted
      throw err;
    }
  }

  // ---- what the screen shows -------------------------------------------
  status() {
    const parsed = this._parsedLicence();
    const linked = !!this.state.token;
    const tests = this.state.manifest.map((e) => {
      const local = this.state.tests[e.id];
      return {
        id: e.id, title: e.title, category: e.category, level: e.level, questionCount: e.question_count,
        validUntil: e.valid_until, attemptsLeft: Math.max(0, e.attempts_left - this._pending(e.id)), simulator: e.simulator,
        downloaded: !!local, updateAvailable: !!local && local.version !== e.version, access: this._access(e.id).reason || 'ok',
      };
    });
    return {
      linked, label: this.state.label, lang: this.state.lang, licenceOk: !!parsed, issuedAt: parsed ? parsed.issued_at : null,
      clockProblem: !!parsed && this.state.maxSeen - this.clock() > 10 * 60 * 1000, tests, pending: this._pending(),
    };
  }

  history() {
    return this.state.results.slice().reverse().map((r) => ({
      clientId: r.client_id, testId: r.test_id, title: r.title, type: r.test_type, takenAt: r.taken_at, score: r.score,
      total: r.total, percent: r.percent, passed: r.passed, status: r.status,
    }));
  }

  setLang(lang) { this.state.lang = lang === 'bg' || lang === 'en' ? lang : null; this._save(); }

  // ---- linking ---------------------------------------------------------
  async link(code) {
    const res = await this.api.pair(String(code || '').trim(), this.hostLabel);
    this.state.token = res.token;
    this.state.publicKey = res.licence_public_key;
    this.state.label = this.hostLabel;
    this._save();
    try { await this.refresh(); } catch (err) { /* linked; the list loads when the computer is online */ }
    return this.status();
  }

  async unlink() {
    if (this.state.token) { try { await this.api.unlink(); } catch (err) { /* the server may be unreachable */ } }
    this._wipeLink();
    return this.status();
  }

  // ---- licence and list ------------------------------------------------
  _applyManifest(data) {
    const parsed = verifyLicence(data.licence, this.state.publicKey);          // throws when it is not signed by the server
    const listed = new Set(parsed.tests.map((t) => t.id));
    this.state.licence = data.licence;
    this.state.manifest = data.tests.filter((t) => listed.has(t.id));
    this.state.maxSeen = advanceClock(this.state.maxSeen, this.clock(), parsed);
    for (const id of Object.keys(this.state.tests)) if (!listed.has(Number(id))) this._purgeTest(id);   // no longer included in the plan
    this._save();
  }

  async _trySync() {
    try { return (await this.syncResults()).sent; } catch (err) {
      if (err && err.status === 401) throw err;       // unlinked: nothing more to do
      return 0;                                         // offline: the results wait
    }
  }

  async refresh() {
    if (!this.state.token) throw new Error('not_linked');
    await this._trySync();                              // first send what was solved, so the attempts left are counted right
    this._applyManifest(await this._guard(this.api.manifest()));
    if (this._pending() > 0 && (await this._trySync()) > 0) {     // results of an earlier link that needed the new licence
      this._applyManifest(await this._guard(this.api.manifest()));
    }
    return this.status();
  }

  // ---- download --------------------------------------------------------
  async download(testId, onProgress = () => {}) {
    const access = this._access(testId);
    if (!access.entry) throw new Error('not_licensed');
    if (['no_licence', 'clock', 'expired'].includes(access.reason)) throw new Error(access.reason);
    const payload = await this._guard(this.api.downloadTest(testId));
    const urls = [];
    for (const q of payload.questions) {
      if (q.image) urls.push(q.image);
      for (const o of q.options) if (o.image) urls.push(o.image);
    }
    const refFor = (url) => crypto.createHash('sha256').update(url).digest('hex').slice(0, 32);
    const unique = [...new Set(urls)];
    let done = 0;
    onProgress({ done, total: unique.length });
    const fresh = new Set();
    let next = 0;
    const worker = async () => {
      while (next < unique.length) {
        const url = unique[next++];
        const { bytes, type } = await this.api.image(url);
        const mime = String(type).split(';')[0].trim().toLowerCase();
        if (!IMAGE_TYPES.includes(mime)) throw new Error('bad_image_type');
        const name = `${this._imagePrefix(testId)}${refFor(url)}.bin`;
        this.vault.writeBin(name, Buffer.concat([Buffer.from(`${mime}\n`), bytes]));
        fresh.add(name);
        onProgress({ done: ++done, total: unique.length });
      }
    };
    await Promise.all(Array.from({ length: Math.min(DOWNLOAD_PARALLEL, unique.length) }, worker));
    for (const q of payload.questions) {
      if (q.image) q.imageRef = refFor(q.image);
      delete q.image;
      for (const o of q.options) { if (o.image) o.imageRef = refFor(o.image); delete o.image; }
    }
    this.vault.writeJson(this._testFile(testId), payload);
    for (const name of this.vault.list(this._imagePrefix(testId))) if (!fresh.has(name)) this.vault.remove(name);   // pictures of an older version
    this.state.tests[testId] = { version: payload.version, title: payload.title, downloadedAt: new Date(this.clock()).toISOString() };
    this._touchClock();
    this._save();
    return this.status();
  }

  removeTest(testId) {
    this._purgeTest(testId);
    this._save();
    return this.status();
  }

  getImage(testId, ref) {
    if (!IMAGE_REF_RE.test(String(ref))) throw new Error('bad_ref');
    const buf = this.vault.readBin(`${this._imagePrefix(testId)}${ref}.bin`);
    if (!buf) return null;
    const cut = buf.indexOf(10);
    const mime = buf.subarray(0, cut).toString('utf8');
    if (!IMAGE_TYPES.includes(mime)) return null;
    return `data:${mime};base64,${buf.subarray(cut + 1).toString('base64')}`;
  }

  // ---- solving ---------------------------------------------------------
  startSession(testId, mode) {
    const access = this._access(testId);
    if (!access.ok) throw new Error(access.reason);
    const test = this.vault.readJson(this._testFile(testId));
    if (!test) throw new Error('not_downloaded');
    this._touchClock();
    const session = engine.createSession(test, mode, this.clock(), this.rng);
    this.sessions.set(session.id, session);
    return engine.publicView(session);
  }

  _session(id) {
    const s = this.sessions.get(id);
    if (!s) throw new Error('no_session');
    return s;
  }

  abort(sessionId) { this.sessions.delete(sessionId); }       // leaving a run without finishing: nothing is saved, no attempt is used

  answer(sessionId, questionId, optionIndex) { return engine.answer(this._session(sessionId), questionId, optionIndex); }

  async finish(sessionId) {
    const session = this._session(sessionId);
    const { result, review } = engine.finish(session, this.clock());
    this.sessions.delete(sessionId);
    const parsed = this._parsedLicence();
    result.user_id = parsed ? parsed.user_id : null;       // a result is only sent for the account that solved it
    this.state.results.push(result);
    this._trimResults();
    this._touchClock();
    this._save();
    try { await this.syncResults(); } catch (err) { /* offline: it is sent at the next sync */ }
    const saved = this.state.results.find((r) => r.client_id === result.client_id);
    return { result: { score: saved.score, total: saved.total, percent: saved.percent, passed: saved.passed, status: saved.status }, review };
  }

  _trimResults() {
    const sent = this.state.results.filter((r) => r.status !== 'pending');
    const drop = Math.max(0, sent.length - MAX_SAVED_RESULTS);
    if (drop > 0) {
      const gone = new Set(sent.slice(0, drop).map((r) => r.client_id));
      this.state.results = this.state.results.filter((r) => !gone.has(r.client_id));
    }
  }

  // ---- results to the server --------------------------------------------
  async syncResults() {
    const parsed = this._parsedLicence();
    if (!this.state.token || !parsed) return { sent: 0 };
    const mine = this.state.results.filter((r) => r.status === 'pending' && (r.user_id === null || r.user_id === parsed.user_id));
    let sent = 0;
    for (let i = 0; i < mine.length; i += 50) {
      const batch = mine.slice(i, i + 50);
      const wire = batch.map(({ client_id, test_id, test_type, answers, question_ids, duration, taken_at }) => ({ client_id, test_id, test_type, answers, question_ids, duration, taken_at }));
      const res = await this._guard(this.api.sendResults(wire));
      for (const row of res.results) {
        const local = this.state.results.find((r) => r.client_id === row.client_id);
        if (!local) continue;
        local.status = row.status;
        if (row.status === 'saved') {
          local.server_result_id = row.result_id;
          if (row.score !== undefined) Object.assign(local, { score: row.score, total: row.total, percent: row.percent, passed: row.passed });   // a repeated send only repeats the id
          sent += 1;
        }
      }
    }
    this._save();
    return { sent };
  }
}

module.exports = { AppService };
