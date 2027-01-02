'use strict';
/*
 * The website without internet: answers the same addresses as the server. Pages come from the website's templates and the
 * data of the last connection (pages.js); everything that only shows data comes from the saved copy of the last answer
 * (snapshots). What needs the server (payment, choosing a test, posting) says so with the website's own message card.
 */
const P = require('./pages');
const { createRenderer } = require('./templates');
const { mirrorFile, readMirror } = require('./mirror');

const TEXT = {
  bg: { offline: 'Няма връзка с интернет. Това работи само онлайн.', website_only: 'Този тест се решава само в сайта.', missing: 'Този тест още не е изтеглен на компютъра. Свържи се с интернет.', clock: 'Часовникът на компютъра е върнат назад. Оправи датата и часа.', expired: 'Достъпът до този тест е изтекъл.', check: 'Свържи се с интернет до {date}, за да продължиш да решаваш.', check_now: 'Свържи се с интернет, за да продължиш да решаваш.' },
  en: { offline: 'No internet connection. This works only online.', website_only: 'This test can be solved only on the website.', missing: 'This test is not on this computer yet. Connect to the internet.', clock: 'The computer clock was set back. Fix the date and time.', expired: 'Access to this test has ended.', check: 'Connect to the internet by {date} to keep solving.', check_now: 'Connect to the internet to keep solving.' },
};
const TYPES = { '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.woff': 'font/woff', '.woff2': 'font/woff2' };

/** Answers kept from the last connection: shown as they were. key = path + query. */
const SNAPSHOTS = [
  '/library', '/settings', '/conventions',
  '/terms', '/privacy', '/cookies', '/about', '/settings/avatar', '/settings/login-history', '/api/my-usage',
  '/api/test-preferences', '/notifications', '/notifications/unread',
  '/feed/latest?limit=50',
];
const snapshotKey = (url) => { const u = new URL(url); u.searchParams.delete('v'); return u.pathname + (u.search || ''); };
const isSnapshot = (key) => SNAPSHOTS.includes(key);

const RENEW = { renew: true };          // the lighthouse screen for renewing opens instead of a page

class OfflineSite {
  constructor({ service, dir, rng = Math.random }) {
    this.service = service;
    this.dir = dir;
    this.rng = rng;
    this.flashes = [];
    this.warned = false;
    this.renderer = null;
  }

  /** Style sheets of other hosts (fonts, icons) that the templates link. */
  fontSheets() {
    const urls = new Set();
    for (const name of ['layouts/base.html', 'user/test.html', 'layouts/user_sidebar.html']) {
      const buf = mirrorFile(this.dir, `templates/${name}`);
      if (buf) for (const m of buf.toString('utf8').matchAll(/<link[^>]+href="(https:\/\/[^"]+)"[^>]*rel="stylesheet"|<link[^>]+rel="stylesheet"[^>]+href="(https:\/\/[^"]+)"/g)) urls.add((m[1] || m[2]).replace(/&amp;/g, '&'));
    }
    return [...urls];
  }

  /** The next page is drawn from the newest templates and data. */
  reset() { this.renderer = null; }

  get ready() { return !!(this.service.context() && readMirror(this.dir)); }

  _ctx() {
    if (!this.renderer) {
      const ctx = this.service.context();
      const mirror = readMirror(this.dir);
      if (!ctx || !mirror) return null;
      this.renderer = { ctx, render: createRenderer({ dir: `${this.dir}/templates`, ctx, versions: mirror.versions }) };
    }
    return this.renderer.ctx;
  }

  _lang(req) { return ['bg', 'en'].includes(req.cookies.landing_lang) ? req.cookies.landing_lang : this._ctx().lang; }

  _page(page, req) {
    const prefs = this._prefs();
    const flashes = this.flashes.splice(0);
    const html = this.renderer.render(page.name, page.vars, { lang: this._lang(req), endpoint: page.endpoint, cookies: req.cookies, flashes, theme: prefs ? prefs.theme : '' });
    return { status: 200, type: 'text/html; charset=utf-8', body: html };
  }

  _go(location, flash, req, category = 'warning') {
    if (flash) this.flashes.push([category, TEXT[this._lang(req)][flash] || flash]);
    return { status: 302, location };
  }

  /** Close to the last day without a connection: said once each time the program is started. */
  _warnCheck(req) {
    const until = this.service.checkWarning();
    if (until === null || this.warned) return;
    this.warned = true;
    const d = new Date(until);
    const date = [d.getDate(), d.getMonth() + 1, d.getFullYear()].map((n) => String(n).padStart(2, '0')).join('.');
    this.flashes.push(['warning', TEXT[this._lang(req)][this.service.checkPassed() ? 'check_now' : 'check'].replace('{date}', date)]);
  }

  _prefs() {
    const snap = this.service.snapshot('/api/test-preferences');
    return snap ? JSON.parse(Buffer.from(snap.body, 'base64').toString('utf8')) : null;
  }

  _savePrefs(change) {
    const prefs = change.reset ? { ...this._ctx().default_preferences } : { ...this._prefs(), ...change };
    this.service.saveSnapshot('/api/test-preferences', { type: 'application/json', body: Buffer.from(JSON.stringify(prefs)).toString('base64') });
    this.service.setPrefsToSend(prefs);
    return json(change.reset ? { success: true, reset: true } : { success: true });
  }

  /** req = { method, url, body: Buffer|null, cookies: {}, navigate: bool } -> { status, type, body, location } */
  handle(req) {
    const url = new URL(req.url);
    const p = url.pathname;
    let m;
    if (p.startsWith('/static/')) return this._static(p.slice(8));
    if (p === '/favicon.ico') return this._static('favicon.ico');
    if ((m = p.match(/^\/qimage\/local\/(\d+)\/([a-f0-9]{32})$/))) {
      const img = this.service.getImage(Number(m[1]), m[2]);
      return img ? { status: 200, type: img.type, body: img.bytes, cache: true } : { status: 404, type: 'text/plain', body: '' };
    }
    if (!this._ctx()) return { status: 503, type: 'text/plain; charset=utf-8', body: TEXT[req.cookies.landing_lang === 'bg' ? 'bg' : 'en'].offline };
    const ctx = this.renderer.ctx;
    const pending = this.service.pendingRuns();
    if (req.method === 'GET') {
      if (p === '/' || p === '/login') return { status: 302, location: '/dashboard' };
      if (p === '/dashboard') { this._warnCheck(req); return this._page(P.dashboard(ctx, pending, (id) => this.service.test(id)), req); }
      if (p === '/history') return this._page(P.history(ctx, pending), req);
      if (p === '/api/history') return json(P.historyApi(ctx, pending, Number(url.searchParams.get('offset') || 0), Number(url.searchParams.get('limit') || 5)));
      if (p === '/ping' || p === '/session-check') return json({ ok: true });
      if (p === '/library/search') return json(this._search(url.searchParams.get('q') || ''));
      if ((m = p.match(/^\/test\/(\d+)(\/mistakes|\/simulator)?$/))) return this._solve(ctx, Number(m[1]), m[2] ? m[2].slice(1) : url.searchParams.get('shuffle') === 'true' ? 'mix' : 'test', req, url);
      if ((m = p.match(/^\/result\/(\d+)$/))) return this._review(ctx, Number(m[1]), req);
      if (p === '/all-mistakes') return this._page(P.allMistakes(ctx, this._mistakeRows(ctx, pending)), req);
      if ((m = p.match(/^\/all-mistakes\/(\d+)\/review$/)) || (m = p.match(/^\/test\/(\d+)\/all-mistakes$/))) return this._allMistakes(ctx, pending, Number(m[1]), p.endsWith('/review'), { mix: 'all_mistakes_mix', mistakes: 'all_mistakes_wrong' }[url.searchParams.get('order')] || 'all_mistakes_test', req, url);
      const snap = this.service.snapshot(snapshotKey(req.url));
      if (snap && p === '/library') return { status: 200, type: snap.type, body: this._library(ctx, pending, Buffer.from(snap.body, 'base64').toString('utf8')) };
      if (snap) return { status: 200, type: snap.type, body: Buffer.from(snap.body, 'base64') };
    }
    if (req.method === 'POST') {
      if ((m = p.match(/^\/test\/(\d+)\/submit$/))) return this._submit(Number(m[1]), JSON.parse(req.body.toString('utf8')));
      if (p === '/set-language') {
        const lang = (req.body.toString('utf8').match(/name="lang"\s+(bg|en)\b/) || [])[1];
        return lang ? { ...json({ success: true, lang }), cookie: { name: 'landing_lang', value: lang } } : json({ success: false }, 400);
      }
      if (p === '/api/test-preferences') return this._savePrefs(JSON.parse(req.body.toString('utf8')));
      if ((m = p.match(/^\/all-mistakes\/(\d+)\/exclude$/))) return this._exclude(ctx, pending, Number(m[1]), JSON.parse(req.body.toString('utf8')));
      if (p === '/notifications/read' || /^\/notifications\/.*\/read$/.test(p)) return json({ success: true });
    }
    if (req.navigate) return this._go('/dashboard', 'offline', req);
    const message = TEXT[this._lang(req)].offline;
    return json({ success: false, error: 'offline', message }, 503);
  }

  _static(rel) {
    const buf = mirrorFile(this.dir, `static/${decodeURIComponent(rel)}`);
    const ext = (rel.match(/\.\w+$/) || [''])[0].toLowerCase();
    return buf ? { status: 200, type: TYPES[ext] || 'application/octet-stream', body: buf } : { status: 404, type: 'text/plain', body: '' };
  }

  /** The saved Library page with what can be solved at this moment. */
  _library(ctx, pending, html) {
    const left = (id) => (this.service.accessProblem(id) === 'no_attempts' ? 0 : 1);
    return html.replace(/^window\.LIB = (\{.*\});$/m, (_m, lib) => `window.LIB = ${JSON.stringify({ ...JSON.parse(lib), solve: P.solveState(ctx, pending, (id) => this.service.test(id), left) }).replace(/</g, '\\u003c')};`);
  }

  _search(q) {
    const needle = q.trim().toLowerCase();
    if (needle.length < 2) return [];
    return this._ctx().library_names.filter((t) => t.title.toLowerCase().includes(needle)).slice(0, 20).map((t) => ({ ...t, question_count: null }));
  }

  // the order of the checks is the one of routes/test_taking.py: access to the test, the limit of the plan, then the page
  /** A test that goes on (?resume=1): its questions in the order they had; null = a new one. */
  _saved(t, type, url) {
    const p = url.searchParams.has('resume') ? this.service.progressOf(t.id, type) : null;
    if (!p) return null;
    const by = new Map(t.questions.map((q) => [String(q.id), q]));
    return { shuffled: p.shuffled, questions: p.question_ids.map((id) => by.get(String(id))).filter(Boolean) };
  }

  _solve(ctx, id, type, req, url) {
    const why = this.service.accessProblem(id);
    if (why === 'no_attempts') return { status: 302, location: '/dashboard?quota_exceeded=1' };
    if (why === 'check_needed') return RENEW;
    if (why === 'clock' || why === 'expired') return this._go('/dashboard', why, req);
    if (why) return this._go('/library', 'website_only', req);
    const t = this.service.test(id);
    if (!t) return this._go('/dashboard', 'missing', req);
    const saved = this._saved(t, type, url);
    if (saved && saved.questions.length) return this._page(type === 'simulator' ? P.simulator(t, saved.questions) : P.test(t, type, saved.questions.map(P.clean)), req);
    const rows = P.allResults(ctx, this.service.pendingRuns());
    if (type === 'simulator') {
      const counts = P.seenCounts(rows.filter((r) => r.test_id === id && r.test_type === 'simulator'));
      return this._page(P.simulator(t, P.pickQuestions(t.questions, t.simulator.questions, counts, this.rng)), req);
    }
    let questions = t.questions.map(P.clean);
    if (type === 'mistakes') {
      const wrong = P.mistakeIds(questions, P.runsOf(ctx, rows, id));
      if (!wrong) return this._go('/dashboard', 'You need at least 2 completed tests (Test or Mix) to use this feature', req, 'error');
      if (!wrong.size) return this._go('/dashboard', 'You have no mistakes from your last 2 tests!', req, 'success');
      questions = questions.filter((q) => wrong.has(String(q.id)));
    }
    return this._page(P.test(t, type, type === 'test' ? questions : P.shuffle(questions, this.rng)), req);
  }

  _mistakeRows(ctx, pending) { return P.mistakeRows(ctx, pending, (id) => this.service.test(id)); }

  // routes/all_mistakes.py: review_all_mistakes and start_all_mistakes
  _allMistakes(ctx, pending, id, reviewOnly, type, req, url) {
    const row = this._mistakeRows(ctx, pending).find((r) => r.test.id === id);
    const back = (text, category) => this._go('/all-mistakes', text, req, category);
    if (!row) return back('All Mistakes is not included in your plan for this test.');
    if (row.offer || (!reviewOnly && row.mode === 'review')) return this._go('/all-mistakes', 'offline', req);          // buying access needs the server
    if (!row.unlocked) return back(`Solve ${row.tests_to_go} more Test or Mix run(s) of this test to unlock All Mistakes.`);
    const t = this.service.test(id);
    if (!t) return this._go('/all-mistakes', 'missing', req);
    if (reviewOnly) return this._page(P.allMistakesReview(ctx, t, row), req);
    if (row.mode === 'pass' && row.pass_left <= 0) return back('You have used all solves of your All Mistakes access.');
    const why = this.service.accessProblem(id);
    if (why === 'no_attempts' && row.mode !== 'pass') return { status: 302, location: '/dashboard?quota_exceeded=1' };
    if (why === 'check_needed') return RENEW;
    if (why && why !== 'no_attempts') return this._go('/all-mistakes', TEXT.en[why] ? why : 'offline', req);
    const mix = type !== 'all_mistakes_test' || (this._prefs() || {}).mistakes_order === 'mix';          // the setting in the test: js/mistakes-order.js
    const out = new Set(row.excluded), wrongOnly = type === 'all_mistakes_wrong';
    const mine = P.mistakesFor(t, row, type).filter((q) => !wrongOnly || !out.has(String(q.id)));          // the questions are chosen only in Load
    const page = (questions, shuffled) => this._page(P.test(t, type, questions, shuffled, wrongOnly ? null : P.choiceFor(mine, row, questions), row.wrong_ids.length), req);
    if (!mine.length) return back(wrongOnly ? 'No mistakes in your last All Mistakes runs.' : 'No mistakes yet - questions you answer wrongly will appear here.', 'success');
    const saved = this._saved(t, type, url);
    const left = saved ? saved.questions.filter((q) => !out.has(String(q.id))) : [];          // left out of solving in the meantime
    if (left.length) return page(left.map(P.clean), saved.shuffled);
    const chosen = mine.filter((q) => !out.has(String(q.id)));
    const questions = chosen.length ? chosen : mine;          // everything is left out: the page opens with all of them, switched off
    return page(mix ? P.shuffle(questions, this.rng) : questions, mix);
  }

  _exclude(ctx, pending, id, body) {
    const row = this._mistakeRows(ctx, pending).find((r) => r.test.id === id);
    if (!row || row.offer || !row.unlocked || !row.wrong_ids.includes(String(body.question_id))) return json({ success: false, message: 'Unknown question.' }, 400);
    this.keepExclusion(id, body);
    this.service.queueExclusion({ test_id: id, question_id: body.question_id, excluded: !!body.excluded });
    const { excluded } = ctx.all_mistakes.rows.find((r) => r.test.id === id);
    return json({ success: true, included: row.wrong_ids.filter((q) => !excluded.includes(q)).length, total: row.wrong_ids.length });
  }

  /** The choice of questions in the pages kept here; also after the server took it, so the next page made here has it at once. */
  keepExclusion(id, { question_id: qid, excluded }) {
    const ctx = this._ctx();
    const saved = ctx && ctx.all_mistakes.rows.find((r) => r.test.id === id);
    if (!saved) return;
    saved.excluded = saved.excluded.filter((q) => q !== String(qid)).concat(excluded ? [String(qid)] : []);
    this.service.saveContext(ctx);
  }

  _submit(id, body) {
    const t = this.service.test(id);
    if (!t) return json({ error: 'offline', message: TEXT.en.missing }, 503);
    const wanted = new Set((body.question_ids || []).map(String));
    const questions = wanted.size ? t.questions.filter((q) => wanted.has(String(q.id))) : t.questions;
    const answers = Object.fromEntries(Object.entries(body.answers || {}).map(([k, v]) => [String(k), Number(v)]));
    const type = body.test_type || 'test';
    const result = P.score(questions, answers, type);
    const run = this.service.recordRun(id, { answers, question_ids: body.question_ids || [], test_type: type, duration: Number(body.duration) || 0, revealed: !!body.revealed, ...result });
    this.service.dropProgress(id, type);          // finished
    return json({ ...result, result_id: P.LOCAL_ID + run.local_id });
  }

  _review(ctx, resultId, req) {
    let id = resultId;
    if (id > P.LOCAL_ID) {
      const run = this.service.runByLocalId(id - P.LOCAL_ID);
      if (run && run.server_result_id) id = run.server_result_id;       // sent in the meantime
    }
    const row = P.allResults(ctx, this.service.pendingRuns()).find((r) => r.id === id);
    const t = row ? this.service.test(row.test_id) : null;
    if (!row || !t) return this._go('/history', row ? 'missing' : 'offline', req);
    if (ctx.review_locked) return { status: 302, location: '/history?review_locked=1' };
    return this._page(P.review(ctx, t, row), req);
  }
}

const json = (value, status = 200) => ({ status, type: 'application/json', body: JSON.stringify(value) });

module.exports = { OfflineSite, SNAPSHOTS, snapshotKey, isSnapshot };
