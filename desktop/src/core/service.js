'use strict';
/*
 * The brain of the program, free of Electron so it can be tested: linking, licence, downloads, the data kept
 * for the time without internet and sending the results. main.js only connects it to the window. All files go through the encrypted Vault.
 */
const crypto = require('node:crypto');
const { verifyLicence, advanceClock, testAccess, CLOCK_TOLERANCE_MS } = require('./licence');
const { newCode, isReply } = require('./renew');

const STATE_FILE = 'state.bin';
const CONTEXT_FILE = 'site-context.bin';
const SNAPSHOT_PREFIX = 'page-';
const PROGRESS_FILE = 'progress.bin';
const SOLVE_TYPES = ['test', 'mix', 'mistakes', 'all_mistakes_test', 'all_mistakes_mix', 'all_mistakes_wrong', 'simulator'];
const snapshotFile = (key) => `${SNAPSHOT_PREFIX}${crypto.createHash('sha256').update(key).digest('hex').slice(0, 32)}.bin`;
const IMAGE_REF_RE = /^[a-f0-9]{32}$/;
const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/gif', 'image/webp'];
const MAX_SAVED_RESULTS = 500;      // finished results kept for the History screen (unsent ones are never dropped)
const DOWNLOAD_PARALLEL = 4;
const DAY_MS = 24 * 3600 * 1000;

const emptyState = () => ({ token: null, publicKey: null, label: null, licence: null, manifest: [], account: null, tests: {}, maxSeen: 0, results: [], lang: null, lastLocalId: 0, prefsToSend: null, renewSecret: null, renewCode: null, renewedUntil: 0, endReason: null });

class AppService {
  constructor({ vault, apiFactory, clock = () => Date.now(), hostLabel, machineHash }) {
    this.vault = vault;
    this.clock = clock;
    this.hostLabel = hostLabel;
    this.machineHash = machineHash;
    this.state = Object.assign(emptyState(), vault.readJson(STATE_FILE) || {});
    for (const r of this.state.results) if (!r.local_id) { this.state.lastLocalId += 1; r.local_id = this.state.lastLocalId; }      // results of an older version of the program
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
    return testAccess(this._parsedLicence(), testId, this.clock(), this.state.maxSeen, this._pending(testId), this._checkUntil());
  }

  /** Until when the program works without asking the server: the date in the signed licence or a later one from the phone. */
  _checkUntil() {
    const parsed = this._parsedLicence();
    return Math.max((parsed && Date.parse(parsed.check_by)) || 0, this.state.renewedUntil || 0);
  }

  /** The date to warn about (ms), or null while there is enough time. */
  checkWarning() {
    const parsed = this._parsedLicence();
    const until = this._checkUntil();
    return parsed && until - this.clock() <= parsed.warn_days * DAY_MS ? until : null;
  }

  checkPassed() { return this.clock() > this._checkUntil(); }

  // ---- renewing through the phone (renew.js) ----------------------------
  renewInfo() {
    if (!this.state.renewCode) { this.state.renewCode = newCode(); this._save(); }
    return { code: this.state.renewCode, until: this._checkUntil(), possible: !!this.state.renewSecret };
  }

  renew(reply) {
    const parsed = this._parsedLicence();
    if (!parsed || !this.state.renewSecret || !this.state.renewCode) throw new Error('no_licence');
    this._touchClock();
    if (this.state.maxSeen - this.clock() > CLOCK_TOLERANCE_MS) throw new Error('clock');
    if (!isReply(this.state.renewSecret, this.state.renewCode, reply)) throw new Error('bad_reply');
    this.state.renewedUntil = this.clock() + parsed.check_days * DAY_MS;
    this.state.renewCode = null;                        // every code works once
    this._save();
    return { until: this.state.renewedUntil };
  }

  _purgeTest(id) {
    this.vault.remove(this._testFile(id));
    for (const name of this.vault.list(this._imagePrefix(id))) this.vault.remove(name);
    delete this.state.tests[id];
  }

  _wipeLink() {
    for (const id of Object.keys(this.state.tests)) this._purgeTest(id);
    this.vault.remove(CONTEXT_FILE);
    this.vault.remove(PROGRESS_FILE);
    for (const name of this.vault.list(SNAPSHOT_PREFIX)) this.vault.remove(name);
    Object.assign(this.state, { token: null, publicKey: null, label: null, licence: null, manifest: [], account: null, tests: {}, prefsToSend: null, exclusions: [], progressDropped: {}, renewSecret: null, renewCode: null, renewedUntil: 0 });
    this._save();
  }

  async _guard(promise) {
    try { return await promise; } catch (err) {
      if (err && err.status === 401) { this.state.endReason = err.code; this._wipeLink(); }      // unlinked on the website, or the account was deleted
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
        downloaded: !!local, updateAvailable: !!local && local.version !== e.version, access: this._access(e.id).reason || 'ok', plan: e.plan,
      };
    });
    return {
      linked, label: this.state.label, accountName: this.state.account ? this.state.account.name : null, accountEmail: this.state.account ? this.state.account.email || '' : '', lang: this.state.lang, licenceOk: !!parsed, issuedAt: parsed ? parsed.issued_at : null,
      clockProblem: !!parsed && this.state.maxSeen - this.clock() > CLOCK_TOLERANCE_MS, tests, pending: this._pending(), endReason: this.state.endReason,
    };
  }

  setLang(lang) { this.state.lang = lang === 'bg' || lang === 'en' ? lang : null; this._save(); }

  // ---- linking ---------------------------------------------------------
  /** confirmed = the user agreed that the other computer of the account loses its access (error confirm_move, err.info = {label, left}). */
  async link(code, confirmed = false) {
    const res = await this.api.pair(String(code || '').trim(), this.hostLabel, await this.machineHash(), confirmed);
    this.state.token = res.token;
    this.state.publicKey = res.licence_public_key;
    this.state.label = this.hostLabel;
    Object.assign(this.state, { endReason: null, renewSecret: null, renewCode: null, renewedUntil: 0 });
    this._save();
    try { await this.refresh(); } catch (err) { /* linked; the list loads when the computer is online */ }
    return this.status();
  }

  async unlink() {
    if (this.state.token) { try { await this.api.unlink(); } catch (err) { if (err && err.status === 401) this.state.endReason = err.code; } }
    this._wipeLink();
    return this.status();
  }

  // ---- licence and list ------------------------------------------------
  _applyManifest(data) {
    const parsed = verifyLicence(data.licence, this.state.publicKey);          // throws when it is not signed by the server
    const listed = new Set(parsed.tests.map((t) => t.id));
    this.state.licence = data.licence;
    this.state.renewSecret = data.renew_secret;
    this.state.manifest = data.tests.filter((t) => listed.has(t.id));
    this.state.account = data.account && typeof data.account.name === 'string' && data.account.name ? { name: data.account.name.slice(0, 100), email: typeof data.account.email === 'string' ? data.account.email.slice(0, 120) : '' } : null;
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
    if (['no_licence', 'clock', 'expired', 'check_needed'].includes(access.reason)) throw new Error(access.reason);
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

  /** The picture of a downloaded question: { type, bytes } or null. */
  getImage(testId, ref) {
    if (!IMAGE_REF_RE.test(String(ref))) return null;
    const buf = this.vault.readBin(`${this._imagePrefix(testId)}${ref}.bin`);
    if (!buf) return null;
    const cut = buf.indexOf(10);
    const type = buf.subarray(0, cut).toString('utf8');
    return IMAGE_TYPES.includes(type) ? { type, bytes: buf.subarray(cut + 1) } : null;
  }

  // ---- what the website's pages need without internet (src/site/offline.js) ---------------------------
  /** The questions of a downloaded test, with addresses of the stored pictures. */
  test(testId) {
    const t = this.vault.readJson(this._testFile(testId));
    if (!t) return null;
    const url = (ref) => `/qimage/local/${Number(testId)}/${ref}`;
    const picture = (x) => { const c = { ...x }; if (c.imageRef) c.image = url(c.imageRef); delete c.imageRef; return c; };
    // what the test is comes from the list of the server: the kept copy may be older (its administration decides how the simulator looks)
    const now = this.state.manifest.find((e) => e.id === Number(testId)) || {};
    const about = Object.fromEntries(['title', 'category', 'level', 'administration'].filter((k) => now[k] !== undefined).map((k) => [k, now[k]]));
    return { ...t, ...about, questions: t.questions.map((q) => ({ ...picture(q), options: q.options.map(picture) })) };
  }

  /** May the test be started now without internet? '' or the reason (licence.js). */
  accessProblem(testId) { this._touchClock(); return this._access(testId).reason; }

  /** Finished runs that the server has not confirmed yet, oldest first. */
  pendingRuns() {
    const parsed = this._parsedLicence();
    return this.state.results.filter((r) => r.status === 'pending' && (r.user_id === null || !parsed || r.user_id === parsed.user_id));
  }

  // ---- tests that were started and not finished (js/test-progress.js), one of each kind for each test ----
  _progress() {
    const all = this.vault.readJson(PROGRESS_FILE) || {};
    for (const [key, p] of Object.entries(all)) {
      if (p.type !== 'all_mistakes') continue;          // kept by 0.6.6 / 0.6.7, before Test and Mix of All Mistakes were told apart
      delete all[key];
      const type = p.shuffled ? 'all_mistakes_mix' : 'all_mistakes_test';
      all[`${p.test_id}:${type}`] = { ...p, type };
    }
    return all;
  }

  progressOf(testId, type) { return this._progress()[`${testId}:${type}`] || null; }

  saveProgress(testId, type, p) {
    if (!SOLVE_TYPES.includes(type) || !this.state.tests[testId] || !Array.isArray(p.question_ids) || !p.question_ids.length || !p.answers) return false;
    const answers = Object.fromEntries(Object.entries(p.answers).filter(([, v]) => Number.isInteger(v)));
    this.vault.writeJson(PROGRESS_FILE, { ...this._progress(), [`${testId}:${type}`]: { test_id: testId, type, question_ids: p.question_ids, answers, at: Number(p.at) || 0, seconds: Number(p.seconds) || 0, shuffled: !!p.shuffled, revealed: !!p.revealed, saved_at: new Date(this.clock()).toISOString() } });
    this._undrop(`${testId}:${type}`);
    return true;
  }

  /** Finished or started again; the account hears about it at the next connection (progressDropped). */
  dropProgress(testId, type) {
    this.state.progressDropped = { ...this.state.progressDropped, [`${testId}:${type}`]: new Date(this.clock()).toISOString() };
    this._save();
    const all = this._progress();
    if (!all[`${testId}:${type}`]) return;
    delete all[`${testId}:${type}`];
    this.vault.writeJson(PROGRESS_FILE, all);
  }

  // The account keeps the same list (routes/test_progress.py), so a test goes on there or here. An entry without `server_at` was changed here
  // and is not in the account yet; with it, it is the copy that the account had at that time.
  _undrop(key) {
    if (!(this.state.progressDropped || {})[key]) return;
    delete this.state.progressDropped[key];
    this._save();
  }

  progressToSend() {
    return { save: Object.values(this._progress()).filter((p) => !p.server_at), drop: Object.keys(this.state.progressDropped || {}) };
  }

  /** The list of the account after everything from here was sent. */
  mergeProgress(items) {
    const all = this._progress(), dropped = this.state.progressDropped || {}, listed = new Map(items.map((p) => [`${p.test_id}:${p.type}`, p]));
    for (const [key, p] of Object.entries(all)) if (p.server_at && !listed.has(key)) delete all[key];          // finished somewhere else
    for (const [key, p] of listed) {
      const mine = all[key];
      if (dropped[key] || !SOLVE_TYPES.includes(p.type) || !this.state.tests[p.test_id] || (mine && (!mine.server_at || mine.server_at === p.saved_at))) continue;
      all[key] = { test_id: p.test_id, type: p.type, question_ids: p.question_ids, answers: p.answers, at: p.at, seconds: p.seconds, shuffled: p.shuffled, revealed: !!p.revealed, saved_at: `${p.saved_at}Z`, server_at: p.saved_at };
    }
    this.vault.writeJson(PROGRESS_FILE, all);
  }

  /** The account took this entry as it was at `savedAt`; answers given in the meantime stay to be sent. */
  progressSent(testId, type, savedAt, serverAt) {
    const all = this._progress(), p = all[`${testId}:${type}`];
    if (!p || p.saved_at !== savedAt) return;
    p.server_at = serverAt;
    this.vault.writeJson(PROGRESS_FILE, all);
  }

  /** What can go on now, newest first. */
  unfinished() {
    return Object.values(this._progress()).map((p) => ({ ...p, title: (this.state.manifest.find((e) => e.id === p.test_id) || {}).title }))
      .filter((p) => p.title && this.state.tests[p.test_id] && !['not_licensed', 'expired', ...(p.type.startsWith('all_mistakes') ? [] : ['no_attempts'])].includes(this.accessProblem(p.test_id)))
      .sort((a, b) => (a.saved_at < b.saved_at ? 1 : -1));
  }

  runByLocalId(localId) { return this.state.results.find((r) => r.local_id === localId) || null; }

  /** Saves a finished run on this computer; it is sent at the next connection. */
  recordRun(testId, { answers, question_ids, test_type, duration, revealed = false, ...result }) {
    const parsed = this._parsedLicence();
    const entry = this.state.manifest.find((e) => e.id === testId) || {};
    this.state.lastLocalId = this.state.lastLocalId + 1;
    const run = {
      client_id: crypto.randomUUID(), local_id: this.state.lastLocalId, status: 'pending', user_id: parsed ? parsed.user_id : null, test_id: testId,
      title: entry.title || '', level: entry.level || '', answers, question_ids, test_type, duration, revealed,
      taken_at: new Date(this.clock()).toISOString().replace(/\.\d+Z$/, 'Z'), ...result,
    };
    this.state.results.push(run);
    this._trimResults();
    this._touchClock();
    this._save();
    return run;
  }

  context() { return this.state.token ? this.vault.readJson(CONTEXT_FILE) : null; }
  saveContext(ctx) { this.vault.writeJson(CONTEXT_FILE, ctx); }

  /** Pages and answers of the website as they were at the last connection. */
  snapshot(key) { return this.state.token ? this.vault.readJson(snapshotFile(key)) : null; }
  saveSnapshot(key, value) { this.vault.writeJson(snapshotFile(key), value); }

  get prefsToSend() { return this.state.prefsToSend || null; }
  /** The user wants the program in a window with a title bar instead of on the whole screen. */
  get windowed() { return !!this.state.windowed; }
  setWindowed(on) { this.state.windowed = !!on; this._save(); }

  setPrefsToSend(v) { this.state.prefsToSend = v; this._save(); }

  /** All Mistakes: questions left out of (or put back into) solving without internet, sent at the next connection. */
  queueExclusion(x) { this.state.exclusions = (this.state.exclusions || []).filter((e) => e.test_id !== x.test_id || e.question_id !== x.question_id).concat([x]); this._save(); }
  get exclusionsToSend() { return this.state.exclusions || []; }
  exclusionSent(x) { this.state.exclusions = this.exclusionsToSend.filter((e) => e !== x); this._save(); }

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
      const wire = batch.map(({ client_id, test_id, test_type, answers, question_ids, duration, taken_at, revealed }) => ({ client_id, test_id, test_type, answers, question_ids, duration, taken_at, revealed }));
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
