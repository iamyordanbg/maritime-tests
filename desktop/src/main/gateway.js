'use strict';
/*
 * Every request of the window passes here. With internet it goes to the website unchanged (so the window IS the website);
 * without internet, or when the server cannot answer, src/site/offline.js answers for the same address.
 */
const { net } = require('electron');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const { isSnapshot, snapshotKey, SNAPSHOTS } = require('../site/offline');
const { LOCAL_ID } = require('../site/pages');
const { biggerBody } = require('../site/bigger');

const RETRY_AFTER_MS = 8000;              // after a failed request the offline pages answer at once for this long, then the network is tried again
const NAV_TIMEOUT_MS = 15000;
const PROGRESS_WAIT_MS = 4000;            // the page does not wait longer for the unfinished tests of the account
const PROGRESS_SEND_MS = 1500;            // answers one after another are sent together
const COOKIE_LIFE_S = 365 * 24 * 3600;
const SERVER_DOWN = new Set([502, 503, 504]);
const CDN = new Set(['cdnjs.cloudflare.com', 'fonts.googleapis.com', 'fonts.gstatic.com']);      // styles and fonts of the pages: kept for offline
const NO_BODY = new Set([101, 204, 205, 304]);

/** One request through Chromium's network, redirects and cookies as the server sent them. { status, headers, body } */
function send(ses, { method, url, headers, body, timeoutMs }) {
  return new Promise((resolve, reject) => {
    const r = net.request({ method, url, session: ses, useSessionCookies: true, credentials: 'include', redirect: 'manual' });
    r._urlLoaderOptions.bypassCustomProtocolHandlers = true;          // the same switch net.fetch() offers; this request must not come back here
    for (const [k, v] of headers) { try { r.setHeader(k, v); } catch (err) { /* a header only the network may set */ } }
    const timer = timeoutMs ? setTimeout(() => { r.abort(); reject(new Error('timeout')); }, timeoutMs) : null;
    const done = (fn, v) => { clearTimeout(timer); fn(v); };
    r.on('redirect', (status, _m, location) => { done(resolve, { status, location, headers: new Headers({ Location: location }), body: null }); r.abort(); });
    r.on('response', (m) => {
      const h = new Headers();
      for (const [k, v] of Object.entries(m.headers)) if (k.toLowerCase() !== 'content-encoding') for (const x of [].concat(v)) h.append(k, x);
      const chunks = [];
      m.on('data', (d) => chunks.push(d));
      m.on('end', () => done(resolve, { status: m.statusCode, headers: h, body: Buffer.concat(chunks) }));
      m.on('error', (e) => done(reject, e));
    });
    r.on('error', (e) => done(reject, e));
    if (body) r.write(body);
    r.end();
  });
}

class Gateway {
  constructor({ ses, origin, getToken, offline, service, cacheDir, onLogout, onNoPages, onRenew, onReload, onExternal, onSolved, onWindow, version }) {
    Object.assign(this, { ses, origin, getToken, offline, service, cacheDir, onLogout, onNoPages, onRenew, onReload, onExternal, onSolved, onWindow, version });
    this.offlineUntil = 0;
    this.signingIn = null;
    this.entry = false;
    fs.mkdirSync(cacheDir, { recursive: true });
  }

  install() {
    const schemes = new Set(['https', new URL(this.origin).protocol.slice(0, -1)]);
    for (const s of schemes) this.ses.protocol.handle(s, (req) => this.handle(req));
  }

  /** The next page is opened from outside (start of the program), like an address typed in a browser. */
  markEntry() { this.entry = true; }

  get isOffline() { return Date.now() < this.offlineUntil || !net.isOnline(); }
  _down() { this.offlineUntil = Date.now() + RETRY_AFTER_MS; }

  async handle(req) {
    const url = new URL(req.url);
    if (url.origin !== this.origin) return this._external(req, url);
    const body = req.body ? Buffer.from(await req.arrayBuffer()) : null;
    const navigate = req.headers.has('upgrade-insecure-requests');
    if (url.pathname === '/program-refresh') { this.onReload(); return new Response(null, { status: 204 }); }          // the refresh button (js/program.js)
    if (url.pathname === '/program-window') return this._window(req.method, url);
    if (url.pathname === '/logout') { this.onLogout(); return new Response(null, { status: 204 }); }
    if (url.pathname === '/test-progress') return this._progress(req.method, url, body);
    if (navigate && url.searchParams.has('resume')) return this._local(req, body, navigate);          // the same questions as before: only this computer knows them
    if (url.pathname.startsWith('/qimage/local/')) return this._local(req, body, navigate);
    const local = url.pathname.match(/^\/result\/(\d+)$/);
    if (local && Number(local[1]) > LOCAL_ID) {
      const run = this.service.runByLocalId(Number(local[1]) - LOCAL_ID);
      if (!run || !run.server_result_id || this.isOffline) return this._local(req, body, navigate);
      return new Response(null, { status: 302, headers: { Location: `/result/${run.server_result_id}` } });
    }
    if (this.isOffline) return this._local(req, body, navigate);
    try {
      const res = await this._online(req, url, body, navigate);
      const noSession = navigate && this._signedOut(url, res);          // the server gave no session: the pages kept here, never a circle of redirects
      if (!noSession && (!SERVER_DOWN.has(res.status) || !this.offline.ready)) return this._respond(req, url, res, navigate, body);
    } catch (err) { this._down(); }
    return this._local(req, body, navigate);
  }

  async _online(req, url, body, navigate) {
    const headers = [...req.headers];
    if (!this.entry) headers.push(['X-Maradtest-Nav', 'inside']);
    if (navigate) this.entry = false;
    const args = { method: req.method, url: req.url, headers, body, timeoutMs: navigate ? NAV_TIMEOUT_MS : 0 };
    let res = await send(this.ses, args);
    if (this._signedOut(url, res)) {                 // the session of the window ended (time, new version of the server): sign in again and repeat
      if (await this.signIn()) res = await send(this.ses, args);
    }
    return res;
  }

  _signedOut(url, res) {
    if (res.status === 401) return !url.pathname.startsWith('/settings/');
    if (!res.location) return false;
    const to = new URL(res.location, this.origin);
    return to.origin === this.origin && (to.pathname === '/login' || (to.pathname === '/' && url.pathname !== '/'));
  }

  /** Website session for the window from the device token. false = the program is not linked any more / no answer. */
  signIn() {
    if (!this.signingIn) {
      this.signingIn = send(this.ses, { method: 'POST', url: `${this.origin}/api/desktop/session`, headers: [['Authorization', `Bearer ${this.getToken()}`]], timeoutMs: NAV_TIMEOUT_MS })
        .then((r) => { if (r.status === 401) this.onLogout(true); return r.status === 200; })
        .finally(() => { this.signingIn = null; });
    }
    return this.signingIn;
  }

  _respond(req, url, res, navigate, body) {
    if (res.location) {
      const to = new URL(res.location, url);
      if (to.origin !== this.origin) {                 // payment page: in the user's own browser
        if (navigate) { this.onExternal(to.href); return new Response(null, { status: 204 }); }
      }
    }
    if (req.method === 'GET' && res.status === 200) {
      const key = snapshotKey(req.url);
      if (isSnapshot(key)) this._keep(key, res);
    }
    const sent = req.method === 'POST' && res.status === 200 && url.pathname.match(/^\/test\/(\d+)\/submit$/);
    if (sent) this.service.dropProgress(Number(sent[1]), JSON.parse(body.toString('utf8')).test_type);          // finished
    const chosen = req.method === 'POST' && res.status === 200 && url.pathname.match(/^\/all-mistakes\/(\d+)\/exclude$/);
    if (chosen) this.offline.keepExclusion(Number(chosen[1]), JSON.parse(body.toString('utf8')));
    if (req.method === 'POST' && res.status === 200 && /^\/(test\/\d+\/submit|library\/|all-mistakes\/|api\/test-preferences|set-language)/.test(url.pathname)) this.onSolved();
    const headers = new Headers(res.headers);
    headers.delete('content-length');
    return new Response(NO_BODY.has(res.status) || res.location ? null : biggerBody(headers.get('content-type'), res.body), { status: res.status, headers });
  }

  /** The menu on the logo (layouts/_program_menu.html): there is no title bar over the pages of the website. */
  _window(method, url) {
    if (method === 'POST') { this.onWindow(url.searchParams.get('do')); return new Response(null, { status: 204 }); }
    return new Response(JSON.stringify({ version: this.version, windowed: this.service.windowed }), { status: 200, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
  }

  /** Tests that were not finished: ?test=&type= one of them (GET, POST = save, DELETE), without them the list for Home. */
  async _progress(method, url, body) {
    const answer = (v) => new Response(JSON.stringify(v), { status: 200, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
    const id = Number(url.searchParams.get('test')), type = url.searchParams.get('type');
    if (method === 'POST') {
      const ok = this.service.saveProgress(id, type, JSON.parse(body.toString('utf8')));
      clearTimeout(this.progressTimer);
      this.progressTimer = setTimeout(() => this.syncProgress(), PROGRESS_SEND_MS);
      return answer({ ok });
    }
    if (method === 'DELETE') { this.service.dropProgress(id, type); await this._syncSoon(); return answer({ ok: true }); }
    await this._syncSoon();
    return answer(id ? this.service.progressOf(id, type) : this.service.unfinished());
  }

  _syncSoon() { return Promise.race([this.syncProgress(), new Promise((done) => setTimeout(done, PROGRESS_WAIT_MS))]); }

  /** The unfinished tests here and in the account become the same; without internet nothing happens and the next call does it. */
  syncProgress() {
    if (this.isOffline) return Promise.resolve();
    if (!this.progressSync) this.progressSync = this._syncProgress().catch(() => {}).finally(() => { this.progressSync = null; });
    return this.progressSync;
  }

  async _syncProgress() {
    const { save, drop } = this.service.progressToSend();
    const at = (testId, type) => `/test-progress?test=${testId}&type=${type}`;
    for (const key of drop) {
      const [testId, type] = key.split(':');
      if ((await this._ask('DELETE', at(testId, type))).status === 200) this.service._undrop(key);
    }
    const sent = [];
    for (const p of save) if ((await this._ask('POST', at(p.test_id, p.type), p)).status === 200) sent.push(p);
    const res = await this._ask('GET', '/test-progress?every=1');
    if (res.status !== 200) return;
    const items = JSON.parse(res.body.toString('utf8'));
    for (const p of sent) {
      const there = items.find((x) => x.test_id === p.test_id && x.type === p.type);
      if (there) this.service.progressSent(p.test_id, p.type, p.saved_at, there.saved_at);
    }
    this.service.mergeProgress(items);
  }

  _keep(key, res) { try { this.service.saveSnapshot(key, { type: res.headers.get('content-type') || 'text/html', body: res.body.toString('base64') }); } catch (err) { /* disk full: only the offline copy is missing */ } }

  /** Pages that only show data, fetched now so they open without internet even when they were never visited. */
  async saveSnapshots() {
    for (const key of SNAPSHOTS) {
      const headers = [['X-Maradtest-Nav', 'inside'], ['X-Requested-With', 'XMLHttpRequest']];
      const url = this.origin + key;
      try {
        let res = await send(this.ses, { method: 'GET', url, headers, timeoutMs: NAV_TIMEOUT_MS });
        if (this._signedOut(new URL(url), res) && await this.signIn()) res = await send(this.ses, { method: 'GET', url, headers, timeoutMs: NAV_TIMEOUT_MS });
        if (res.status === 200) this._keep(key, res);
      } catch (err) { this._down(); return; }
    }
  }

  /** A request of the program itself with the session of the window. */
  async _ask(method, p, value) {
    const args = { method, url: this.origin + p, headers: [['Content-Type', 'application/json'], ['X-Requested-With', 'XMLHttpRequest']], body: value === undefined ? null : Buffer.from(JSON.stringify(value)), timeoutMs: NAV_TIMEOUT_MS };
    let res = await send(this.ses, args);
    if (this._signedOut(new URL(args.url), res) && await this.signIn()) res = await send(this.ses, args);
    return res;
  }

  async _post(p, value) { return (await this._ask('POST', p, value)).status; }

  /** Reading settings and All Mistakes choices that were made without internet. */
  async sendChoices() {
    const prefs = this.service.prefsToSend;
    if (prefs && await this._post('/api/test-preferences', prefs) === 200) this.service.setPrefsToSend(null);
    for (const x of this.service.exclusionsToSend) {
      const status = await this._post(`/all-mistakes/${x.test_id}/exclude`, { question_id: x.question_id, excluded: x.excluded });
      if (status === 200 || status === 400 || status === 403) this.service.exclusionSent(x);          // refused = that question is no longer a mistake
    }
  }

  async cookies() { return Object.fromEntries((await this.ses.cookies.get({ url: this.origin })).map((c) => [c.name, c.value])); }

  setCookie(name, value) { return this.ses.cookies.set({ url: this.origin, name, value, sameSite: 'lax', expirationDate: Date.now() / 1000 + COOKIE_LIFE_S }); }

  async _local(req, body, navigate) {
    if (navigate && !this.offline.ready) { this.onNoPages(); return new Response(null, { status: 204 }); }          // nothing to show yet: back to the lighthouse screen
    let out;
    try { out = this.offline.handle({ method: req.method, url: req.url, body, navigate, cookies: await this.cookies() }); } catch (err) {
      console.error('offline page', req.url, err);
      out = { status: 500, type: 'text/plain; charset=utf-8', body: String((err && err.message) || err) };
    }
    if (out.renew) { this.onRenew(); return new Response(null, { status: 204 }); }
    if (out.cookie) await this.setCookie(out.cookie.name, out.cookie.value);
    if (out.location) return new Response(null, { status: out.status, headers: { Location: out.location } });
    return new Response(biggerBody(out.type, out.body), { status: out.status, headers: { 'Content-Type': out.type, 'Cache-Control': out.cache ? 'max-age=86400' : 'no-store' } });
  }

  // ---- other hosts: pictures of questions, fonts and icons of the pages -----------------------------------
  _cacheFile(url) { return path.join(this.cacheDir, crypto.createHash('sha256').update(url).digest('hex')); }

  _cached(url) {
    try { const f = this._cacheFile(url); return { headers: new Headers(JSON.parse(fs.readFileSync(`${f}.json`, 'utf8'))), body: fs.readFileSync(f) }; } catch (err) { return null; }
  }

  async _external(req, url) {
    const keep = CDN.has(url.host) && req.method === 'GET';
    if (keep) { const hit = this._cached(url.href); if (hit) return new Response(hit.body, { status: 200, headers: hit.headers }); }
    const body = req.body ? Buffer.from(await req.arrayBuffer()) : null;
    try {
      const res = await send(this.ses, { method: req.method, url: req.url, headers: [...req.headers], body });
      if (keep && res.status === 200) this._store(url.href, res);
      return new Response(NO_BODY.has(res.status) || res.location ? null : res.body, { status: res.status, headers: res.headers });
    } catch (err) { return Response.error(); }
  }

  _store(url, res) {
    const f = this._cacheFile(url);
    const headers = { 'content-type': res.headers.get('content-type') || '', 'access-control-allow-origin': '*' };
    fs.writeFileSync(f, res.body);
    fs.writeFileSync(`${f}.json`, JSON.stringify(headers));
  }

  /** The style sheets of the other hosts that the pages link, with the Latin and Cyrillic fonts they name. */
  async saveFonts(sheets, userAgent) {
    const get = async (url) => {
      const hit = this._cached(url);
      if (hit) return hit;
      const res = await send(this.ses, { method: 'GET', url, headers: [['User-Agent', userAgent]], timeoutMs: NAV_TIMEOUT_MS });
      if (res.status === 200) { this._store(url, res); return res; }
      return null;
    };
    for (const sheet of sheets) {
      const res = await get(sheet);
      if (!res) continue;
      const css = res.body.toString('utf8');
      const blocks = css.includes('/* latin */') ? css.split('/* ').filter((b) => /^(latin|cyrillic) \*\//.test(b)) : [css];
      const urls = new Set(blocks.flatMap((b) => [...b.matchAll(/url\(["']?([^"')]+\.woff2[^"')]*)["']?\)/g)].map((m) => new URL(m[1], sheet).href)));
      for (const u of urls) if (CDN.has(new URL(u).host)) await get(u);
    }
  }
}

module.exports = { Gateway, send };
