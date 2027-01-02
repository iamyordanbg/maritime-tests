'use strict';
/* The website and the program draw the same page from the same templates: every page is compared character by character.
   A change in a template that the program cannot draw the same way fails here. Needs python3 with the project requirements. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createRenderer } = require('../src/site/templates');
const P = require('../src/site/pages');

const TEMPLATES = path.join(__dirname, '..', '..', 'app', 'templates');
const ENTITIES = { '&#34;': '"', '&quot;': '"', '&#39;': "'", '&#96;': '`', '&#92;': '\\' };
const norm = (s) => s.replace(/&(#34|quot|#39|#96|#92);/g, (m) => ENTITIES[m]).replace(/\r/g, '').replace(/\u00ad|\\u00ad/g, '').trimEnd().split('\n');      // the two engines write the same character differently; the word breaks (soft hyphens) are only on the website until the next version
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'parity-'));
let data;
const load = (name) => JSON.parse(fs.readFileSync(path.join(dir, name), 'utf8'));

function renderer(lang) {
  const { ctx, files } = load(`ctx-${lang}.json`);
  const versions = Object.fromEntries(files.filter((f) => f.path.startsWith('static/')).map((f) => [f.path.slice(7), f.v]));
  return { ctx, render: createRenderer({ dir: TEMPLATES, ctx, versions }) };
}

function same(site, app, what) {
  const a = norm(site), b = norm(app);
  const i = a.findIndex((line, n) => line !== b[n]);
  assert.ok(i === -1 && a.length === b.length, `${what}, line ${i + 1}\n  site: ${a[i]}\n  app : ${b[i]}`);
}

test.before(() => {
  execFileSync('python3', ['-I', '-W', 'ignore', path.join(__dirname, 'parity_pages.py'), dir], { stdio: ['ignore', 'ignore', 'inherit'] });
  data = load('pages.json');
});
test.after(() => fs.rmSync(dir, { recursive: true, force: true }));

function build(ctx, url, qids) {
  const m = url.match(/\/(?:test|result|all-mistakes)\/(\d+)/);
  const pick = (t) => { const by = new Map(t.questions.map((q) => [q.id, q])); return qids.map((i) => by.get(i)); };      // random orders: the one the server had
  const rows = () => P.mistakeRows(ctx, [], (id) => data.tests[id]);
  if (url === '/dashboard') return P.dashboard(ctx, [], (id) => data.tests[id]);
  if (url === '/history') return P.history(ctx, []);
  if (url === '/all-mistakes') return P.allMistakes(ctx, rows());
  if (url.endsWith('/review')) return P.allMistakesReview(ctx, data.tests[m[1]], rows().find((r) => r.test.id === Number(m[1])));
  if (url.startsWith('/result/')) { const row = P.allResults(ctx, []).find((r) => r.id === Number(m[1])); return P.review(ctx, data.tests[row.test_id], row); }
  const t = data.tests[m[1]];
  if (url.endsWith('/simulator')) return P.simulator(t, pick(t));
  if (url.includes('/all-mistakes')) {
    const type = `all_mistakes_${{ mix: 'mix', mistakes: 'wrong' }[url.split('order=')[1]] || 'test'}`;
    const row = rows().find((r) => r.test.id === t.id), shown = pick(t).map(P.clean);
    return P.test(t, type, shown, url.includes('order='), type === 'all_mistakes_wrong' ? null : P.choiceFor(P.mistakesFor(t, row, type), row, shown), row.wrong_ids.length);
  }
  return P.test(t, url.endsWith('/mistakes') ? 'mistakes' : url.includes('shuffle') ? 'mix' : 'test', pick(t).map(P.clean));
}

test('every page is the same, in both languages', () => {
  const by = { bg: renderer('bg'), en: renderer('en') };
  assert.ok(data.pages.length >= 40);
  for (const p of data.pages) {
    const { ctx, render } = by[p.lang];
    const page = build(ctx, p.url, p.qids);
    assert.equal(page.name, p.name);
    same(p.html, render(page.name, page.vars, { lang: p.lang, endpoint: page.endpoint, cookies: p.cookies }), `${p.url} (${p.lang})`);
  }
});

test('runs solved without internet change the pages exactly as the server does after it receives them', () => {
  const { ctx, render } = renderer('bg');
  const draw = (page) => render(page.name, page.vars, { lang: 'bg', endpoint: page.endpoint, cookies: {} });
  const ids = (s) => data.result_ids.reduce((x, id, i) => x.replaceAll(`/result/${id}"`, `/result/${P.LOCAL_ID + i + 1}"`), s);
  const testOf = (id) => data.tests[id];
  same(data.after['/dashboard'], draw(P.dashboard(ctx, data.pending, testOf)), '/dashboard');
  same(ids(data.after['/history']), draw(P.history(ctx, data.pending)), '/history');
  const rows = P.mistakeRows(ctx, data.pending, testOf);
  same(data.after['/all-mistakes'], draw(P.allMistakes(ctx, rows)), '/all-mistakes');
  same(data.after['/all-mistakes/1/review'], draw(P.allMistakesReview(ctx, testOf(1), rows.find((r) => r.test.id === 1))), 'review');
  const site = JSON.parse(data.after['/api/history?offset=0&limit=50']).items, app = P.historyApi(ctx, data.pending, 0, 50).items;
  assert.equal(site.length, app.length);
  for (let i = 0; i < site.length; i++) for (const k of ['title', 'taken_at', 'percent', 'score', 'total', 'passed', 'test_type', 'display_seq', 'display_id']) assert.equal(app[i][k], site[i][k], `history ${i} ${k}`);
});

test('the offline site: addresses, All Mistakes, submit, access and messages', () => {
  const { OfflineSite } = require('../src/site/offline');
  const mirror = path.join(dir, 'site');
  fs.mkdirSync(path.join(mirror, 'static/css'), { recursive: true });
  fs.symlinkSync(TEMPLATES, path.join(mirror, 'templates'));
  fs.writeFileSync(path.join(mirror, 'static/css/a.css'), 'x{}');
  fs.writeFileSync(path.join(mirror, 'manifest.json'), JSON.stringify({ version: '1', files: [{ path: 'static/css/a.css', v: 5 }] }));
  const { ctx } = load('ctx-bg.json');
  const runs = [], queued = [], snaps = {};
  let problem = '';
  const service = {
    context: () => ctx, saveContext() {}, pendingRuns: () => runs, test: (id) => data.tests[id] || null, accessProblem: () => problem, checkWarning: () => null, checkPassed: () => false, state: { manifest: [{ id: 1, title: 'F2-Cargo BG', category: 'deck', question_count: 80 }] },
    snapshot: (k) => snaps[k] || null, saveSnapshot: (k, v) => { snaps[k] = v; }, setPrefsToSend: (v) => { service.prefs = v; }, queueExclusion: (x) => queued.push(x), getImage: () => null, progressOf: () => service.progress || null, dropProgress: () => { service.progress = null; }, runByLocalId: (n) => runs.find((r) => r.local_id === n) || null,
    recordRun: (id, r) => { const run = { ...r, test_id: id, local_id: runs.length + 1, title: 'F2-Cargo BG', level: 'Operational Level', taken_at: new Date().toISOString().replace(/\.\d+Z$/, 'Z'), status: 'pending' }; runs.push(run); return run; },
  };
  const site = new OfflineSite({ service, dir: mirror });
  const get = (p) => site.handle({ method: 'GET', url: `http://x.test${p}`, body: null, cookies: { landing_lang: 'bg' }, navigate: true });
  const post = (p, v) => { const r = site.handle({ method: 'POST', url: `http://x.test${p}`, body: Buffer.from(JSON.stringify(v)), cookies: {}, navigate: false }); return { status: r.status, ...JSON.parse(r.body) }; };

  assert.equal(get('/static/css/a.css?v=5').body.toString(), 'x{}');
  assert.equal(get('/static/..%2fmanifest.json').status, 404);
  for (const p of ['/dashboard', '/history', '/all-mistakes', '/all-mistakes/1/review', '/test/1', '/test/1?shuffle=true', '/test/1/mistakes', '/test/1/simulator', '/test/1/all-mistakes', '/result/1']) assert.equal(get(p).status, 200, p);
  const mine = JSON.parse(get('/test/1/all-mistakes').body.match(/allQuestions: (.*),\n/)[1]).map((q) => q.id);
  const out = post('/all-mistakes/1/exclude', { question_id: mine[0], excluded: true });
  assert.deepEqual([out.success, out.included, out.total], [true, mine.length - 1, mine.length]);
  assert.equal(queued.length, 1);
  assert.ok(!JSON.parse(get('/test/1/all-mistakes').body.match(/allQuestions: (.*),\n/)[1]).some((q) => q.id === mine[0]));
  // Mistakes of All Mistakes: only what was wrong in the last runs of All Mistakes, without the question left out
  const again = () => JSON.parse(get('/test/1/all-mistakes?order=mistakes').body.match(/allQuestions: (.*),\n/)[1]).map((q) => q.id).sort((a, b) => a - b);
  const first = again();
  assert.ok(first.length && !first.includes(mine[0]) && first.length < mine.length);
  const right = Object.fromEntries(data.tests[1].questions.map((q) => [q.id, q.id % 4])), gone = first[0];
  for (const wrong of [first[1], first[2]]) post('/test/1/submit', { answers: { ...right, [wrong]: (wrong + 1) % 4 }, question_ids: mine, test_type: wrong === first[1] ? 'all_mistakes_test' : 'all_mistakes_mix', duration: 5 });
  assert.deepEqual(again(), [first[1], first[2]]);
  service.progress = { question_ids: [gone, mine[0]], answers: {}, shuffled: true };
  const resumed = get('/test/1/all-mistakes?order=mix&resume=1').body;
  assert.deepEqual(JSON.parse(resumed.match(/allQuestions: (.*),\n/)[1]).map((q) => q.id), [gone]);
  assert.match(resumed, /testType: 'all_mistakes_mix'/);
  assert.match(get('/result/' + (P.LOCAL_ID + 2)).body, /All Mistakes/);
  service.progress = null;
  // the switches of the page: what is off, with the questions themselves; everything off -> the page opens with all of them
  const choice = (p) => JSON.parse(get(p).body.match(/MISTAKES_CHOICE = (.*);<\/script>/)[1]);
  assert.deepEqual([choice('/test/1/all-mistakes').off, choice('/test/1/all-mistakes').hidden.map((q) => q.id)], [[mine[0]], [mine[0]]]);
  assert.doesNotMatch(get('/test/1/all-mistakes?order=mistakes').body, /MISTAKES_CHOICE|amChoose/);          // only Load has them
  for (const id of mine.slice(1)) post('/all-mistakes/1/exclude', { question_id: id, excluded: true });
  assert.deepEqual([choice('/test/1/all-mistakes').off, choice('/test/1/all-mistakes').hidden], [mine, []]);
  assert.equal(post('/all-mistakes/1/exclude', { question_id: 99999, excluded: true }).success, false);
  for (const id of mine) post('/all-mistakes/1/exclude', { question_id: id, excluded: false });
  assert.deepEqual(choice('/test/1/all-mistakes').off, []);
  runs.length = 0;

  const answers = Object.fromEntries(data.tests[1].questions.map((q) => [q.id, q.id % 4]));
  const res = post('/test/1/submit', { answers, question_ids: data.tests[1].questions.map((q) => q.id), test_type: 'test', duration: 9 });
  assert.deepEqual([res.percent, res.passed, res.result_id], [100, true, P.LOCAL_ID + 1]);
  assert.match(get(`/result/${res.result_id}`).body, /100\.0% \(80\/80\)/);
  assert.deepEqual(post('/api/test-preferences', { reset: true }), { status: 200, success: true, reset: true });
  assert.deepEqual(service.prefs, ctx.default_preferences);

  problem = 'no_attempts';
  assert.equal(get('/test/1').location, '/dashboard?quota_exceeded=1');
  problem = 'expired';
  assert.equal(get('/test/1/simulator').location, '/dashboard');
  assert.match(get('/dashboard').body, /flash-container[\s\S]*Достъпът до този тест е изтекъл/);
  assert.equal(get('/activate/department').location, '/dashboard');
  assert.equal(post('/support/tickets', {}).status, 503);
});
