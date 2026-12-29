'use strict';
/* The view functions of the pages that work without internet (routes/dashboard.py, test_taking.py, tests.py):
   they collect the variables; the page itself is the website's template. */
const { revive, PyDate, PyFloat } = require('./templates');
const { PASS_PERCENT, READY_RUNS, scaleOf, score, mistakeIds, wrongIn, shuffle, pickQuestions, seenCounts } = require('../core/exam');

const LOCAL_ID = 9e12;                    // address numbers of results that the server has not received yet: /result/9000000000001
const pad = (n, w) => String(n).padStart(w, '0');

/** The code the dashboard shows with a result: <code of the plan><ddmmyy>-<number of the run within that plan>. */
function codeSequence(ctx) {
  const parts = (id) => { const m = id.match(/^(.*)\d{6}-(\d+)$/); return m ? { code: m[1], n: Number(m[2]) } : null; };
  const known = ctx.results.map((r) => ({ test: r.test_id, ...parts(r.api_item.display_id) }));
  const next = new Map();
  return (testId) => {
    const info = ctx.dashboard.test_grant_info[testId];
    const last = known.find((k) => k.test === testId);
    const code = last ? last.code : info ? info.subscription_code : `BG${ctx.free_code}`;
    const n = (next.has(code) ? next.get(code) : Math.max(0, ...known.filter((k) => k.code === code).map((k) => k.n))) + 1;
    next.set(code, n);
    return { code, n };
  };
}

/** Results of this computer that wait for the server, as rows of the History page (newest first). */
function pendingRows(ctx, pending) {
  const sequence = codeSequence(ctx);
  return pending.map((r, i) => {
    const own = sequence(r.test_id);
    const taken = new PyDate(r.taken_at);
    const seq = ctx.result_seq + i + 1;
    const title = r.title || '';
    const id = `BG${ctx.free_code}${taken.strftime('%d%m%y')}-${pad(seq, 3)}`;
    return {
      id: LOCAL_ID + r.local_id, local: true, test: { id: r.test_id, title, level: r.level || '' }, test_id: r.test_id, score: r.score, total: r.total,
      percent: new PyFloat(r.percent), passed: r.passed, test_type: r.test_type, taken_at: taken, display_id: id, review_seq: ctx.results.length + i + 1,
      answers: r.answers, question_ids: r.question_ids,
      api_item: { title: title.slice(0, 45) + (title.length > 45 ? '...' : ''), taken_at: taken.strftime('%d.%m.%Y %H:%M'), percent: r.percent, score: r.score, total: r.total, passed: r.passed, test_type: ctx.type_labels[r.test_type] || 'Test', result_id: LOCAL_ID + r.local_id, display_seq: seq, display_id: `${own.code}${taken.strftime('%d%m%y')}-${pad(own.n, 3)}`, test_id: r.test_id },
    };
  }).reverse();
}

function allResults(ctx, pending) { return [...pendingRows(ctx, pending), ...ctx.results.map(revive)]; }

const cardsOf = (d) => [...new Set([...d.all_cards, ...d.gold_cards, ...d.plan_cards])];

/** The dashboard with the runs that were solved since the last connection already counted. */
/** testOf(id) = the questions of a downloaded test, to see whether the runs of this computer left mistakes. */
function dashboard(ctx, pending, testOf) {
  const d = revive(ctx.dashboard);
  const rows = allResults(ctx, pending);
  for (const r of pending) {
    d.total_tests += 1;
    if (r.passed) d.passed_tests += 1;
    // one run is counted by the plan / code that owns the test: the card with the test that has attempts left
    const card = cardsOf(d).find((c) => c.tests.some((t) => t.id === r.test_id) && (c.per_test ? c.per_test[r.test_id].remaining : c.tests_remaining) > 0);
    if (card) {
      const same = cardsOf(d).filter((c) => c.subscription_code === card.subscription_code);
      for (const c of same) {
        c.tests_remaining = Math.max(0, c.tests_remaining - 1);
        if (c.per_test) c.per_test[r.test_id].remaining = Math.max(0, c.per_test[r.test_id].remaining - 1);
      }
    }
    const runs = runsOf(ctx, rows, r.test_id);
    if (r.test_id in d.mistakes_runs) d.mistakes_runs[r.test_id] = runs.length;
    if (runs.length >= 2) {
      d.mistakes_unlocked_by_test[r.test_id] = true;
      const t = testOf(r.test_id);
      if (t) d.mistakes_clean[r.test_id] = !mistakeIds(t.questions, runs).size;
    }
  }
  d.pass_percent = PASS_PERCENT;
  d.readiness = Object.fromEntries(Object.keys(d.test_grant_info).map((id) => [id, scaleOf(rows.filter((r) => r.test_id === Number(id)), READY_RUNS)]));
  return { name: 'user/dashboard.html', endpoint: 'dashboard.user_dashboard', vars: { user: revive(ctx.user), ...d } };
}

/** window.LIB.solve of the Library (services/desktop_site.py: solve_state), with the runs that wait for the server. */
function solveState(ctx, pending, testOf, left) {
  const d = dashboard(ctx, pending, testOf).vars;
  return Object.fromEntries(Object.keys(d.test_grant_info).map((id) => [id, { left: left(Number(id)), runs: d.mistakes_runs[id] || 0, clean: d.mistakes_clean[id] || false }]));
}

function history(ctx, pending) {
  const results = allResults(ctx, pending);
  return { name: 'user/history.html', endpoint: 'dashboard.history', vars: { user: revive(ctx.user), results, has_test: !results.length && ctx.dashboard.all_cards.length > 0, review_locked: ctx.review_locked, pass_percent: PASS_PERCENT, scale: scaleOf(results) } };
}

function historyApi(ctx, pending, offset, limit) {
  const items = [...pendingRows(ctx, pending).map((r) => r.api_item), ...ctx.results.map((r) => ({ ...r.api_item, percent: Number(revive(r.api_item.percent)) }))];
  return { items: items.slice(offset, offset + limit), has_more: offset + limit < items.length, total_count: items.length };
}

// services/all_mistakes.py: RUN_TYPES (all of them start so), AGAIN_TYPES, AGAIN_RUNS
const isAllMistakes = (type) => type.startsWith('all_mistakes');
const AGAIN_TYPES = ['all_mistakes', 'all_mistakes_test', 'all_mistakes_mix'], AGAIN_RUNS = 2;

/** The rows of All Mistakes with the runs solved since the last connection (services/all_mistakes.py summary). */
function mistakeRows(ctx, pending, testOf) {
  const rows = revive(ctx.all_mistakes.rows), results = allResults(ctx, pending);
  for (const row of rows) {
    const since = row.start ? row.start.iso : '';
    const mine = pending.filter((r) => r.test_id === row.test.id && r.taken_at.replace('Z', '') >= since && r.taken_at.replace('Z', '') <= row.sub_end.iso);
    row.solved += mine.filter((r) => ctx.all_mistakes.unlock_types.includes(r.test_type)).length;
    row.tests_to_go = Math.max(0, row.needed - row.solved);
    row.unlocked = row.unlocked || row.solved >= row.needed;
    if (row.pass_left !== null) row.pass_left = Math.max(0, row.pass_left - mine.filter((r) => isAllMistakes(r.test_type)).length);
    const t = testOf(row.test.id);
    if (t) {          // services/all_mistakes.py again()
      const last = results.filter((r) => r.test_id === row.test.id && AGAIN_TYPES.includes(r.test_type) && r.taken_at.iso >= since).slice(0, AGAIN_RUNS);
      row.again_runs = last.length;
      row.again_ids = [...wrongIn(t.questions, last)];
      row.again_count = row.again_ids.filter((id) => !row.excluded.includes(id)).length;
    }
    if (t && mine.length) {
      const byId = new Map(t.questions.map((q) => [String(q.id), q]));
      const wrong = new Set(row.wrong_ids);
      for (const run of mine) for (const [id, i] of Object.entries(run.answers)) { const q = byId.get(id); if (q && !(q.options[i] && q.options[i].isCorrect === true)) wrong.add(id); }
      row.wrong_ids = [...wrong];
      row.wrong_count = wrong.size;
    }
  }
  return rows;
}

/** The mistakes of a way of All Mistakes (routes/all_mistakes.py start_all_mistakes), also the ones that are switched off. */
function mistakesFor(t, row, type) {
  const all = new Set(type === 'all_mistakes_wrong' ? row.again_ids : row.wrong_ids);
  return t.questions.filter((q) => all.has(String(q.id))).map(clean);
}

/** What "Choose questions" needs: the order, which ones are off, and those of them that the page does not show. */
function choiceFor(mine, row, shown) {
  const off = mine.filter((q) => row.excluded.includes(String(q.id))), here = new Set(shown.map((q) => q.id));
  return { order: mine.map((q) => q.id), off: off.map((q) => q.id), hidden: off.filter((q) => !here.has(q.id)) };
}

function allMistakes(ctx, rows) { return { name: 'user/all_mistakes.html', endpoint: 'all_mistakes.all_mistakes_page', vars: { user: revive(ctx.user), rows, locked: !rows.length } }; }

function allMistakesReview(ctx, t, row) {
  const wrong = new Set(row.wrong_ids);
  return { name: 'user/all_mistakes_review.html', endpoint: 'all_mistakes.review_all_mistakes', vars: { user: revive(ctx.user), test: testView(t), questions: t.questions.filter((q) => wrong.has(String(q.id))).map(clean), excluded: row.excluded, mode: row.mode, ends_at: row.ends_at } };
}

const testView = (t) => ({ id: t.id, title: t.title, level: t.level, category: t.category, administration: t.administration || null });

/** Test (in order), Mix, Mistakes or All Mistakes (all_mistakes_test, _mix, _wrong), with the questions in the order they are shown. */
function test(t, type, questions, shuffled = type !== 'test', choice = null) {
  const all = isAllMistakes(type);
  const vars = { test: testView(t), questions, shuffle: shuffled, test_type: all ? 'all_mistakes' : type, is_demo: false };
  if (all) Object.assign(vars, { run_type: type, choice });
  if (type === 'test' || type === 'mix') vars.is_free_plan = false;
  return { name: 'user/test.html', endpoint: all ? 'all_mistakes.start_all_mistakes' : type === 'mistakes' ? 'test_taking.test_mistakes' : 'test_taking.take_test', vars };
}

function simulator(t, questions) {
  const soft = questions.map((q) => (q.soft ? { ...q, question: q.soft.question, options: q.options.map((o, i) => ({ ...o, text: q.soft.options[i] })) } : q));
  return { name: 'user/simulator.html', endpoint: 'test_taking.simulator', vars: { test: testView(t), questions: soft.map(clean), time_limit: t.simulator.minutes, is_free_plan: false } };
}

const clean = (q) => { const c = { ...q }; delete c.soft; return c; };

/** The Test / Mix runs that count for Mistakes: this test, since the plan that owns it was activated, newest first. */
function runsOf(ctx, rows, testId) {
  const info = ctx.dashboard.test_grant_info[testId];
  const since = info && info.activated_at ? new PyDate(info.activated_at.$date).iso : '';
  return rows.filter((r) => r.test_id === testId && (r.test_type === 'test' || r.test_type === 'mix') && r.taken_at.iso >= since);
}

function review(ctx, t, row) {
  const byId = new Map(t.questions.map((q) => [String(q.id), q]));
  const ids = row.question_ids.length ? row.question_ids.map(String) : [...byId.keys()];
  const questions = ids.filter((id) => byId.has(id)).map((id) => {
    const q = byId.get(id);
    const sel = row.answers[id];
    return { id: q.id, question: q.question, options: q.options, selected_idx: sel === undefined ? null : sel, image: q.image };
  });
  return { name: 'user/result_review.html', endpoint: 'tests.view_result', vars: { test: testView(t), result: row, user_seq: row.review_seq, questions, test_type_label: ctx.type_labels[row.test_type] || 'Test' } };
}

module.exports = { LOCAL_ID, allResults, solveState, dashboard, history, historyApi, mistakeRows, mistakesFor, choiceFor, allMistakes, allMistakesReview, test, simulator, review, runsOf, clean, score, mistakeIds, shuffle, pickQuestions, seenCounts };
