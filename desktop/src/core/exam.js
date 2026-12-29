'use strict';
/* The rules of the website for a run that is solved without internet, ported 1:1:
   score() = services/results.py score_answers, mistakeIds() = routes/test_taking.py test_mistakes,
   pickQuestions() = services/simulator_pick.py. The server scores every result again when it is sent. */

const PASS_PERCENT = 90;
// services/readiness.py
const LOW_PERCENT = 70, READY_CHOICES = [5, 10, 15, 0], READY_TYPES = ['test', 'mix', 'simulator'];
const round1 = (x) => Number(x.toFixed(1));
/** Python's round() to a whole number: halves go to the even one. */
function roundEven(x) { const f = Math.floor(x); return x - f === 0.5 ? (f % 2 === 0 ? f : f + 1) : Math.round(x); }

/** services/readiness.py scale_of(): results newest first, last 0 = all; null when nothing counts. */
function scaleOf(results, last) {
  const counted = results.filter((r) => READY_TYPES.includes(r.test_type)).slice(0, last || undefined).map((r) => Number(r.percent));
  if (!counted.length) return null;
  const percent = roundEven(counted.reduce((a, b) => a + b, 0) / counted.length);
  return { percent, level: percent >= PASS_PERCENT ? 'ok' : percent < LOW_PERCENT ? 'low' : 'mid' };
}

/** services/readiness.py scales_of() */
const scalesOf = (results) => READY_CHOICES.map((runs) => ({ runs, scale: scaleOf(results, runs) }));

function score(questions, answers, type) {
  let right = 0;
  for (const q of questions) {
    const sel = answers[String(q.id)];
    if (Number.isInteger(sel) && q.options[sel] && q.options[sel].isCorrect === true) right += 1;
  }
  const total = questions.length;
  const percent = total > 0 ? round1((right / total) * 100) : 0;
  const passed = type === 'simulator' ? (total - right <= roundEven(total * 0.10) || percent >= PASS_PERCENT) : percent >= PASS_PERCENT;
  return { score: right, total, percent, passed };
}

/** runs = the last finished Test / Mix runs, newest first. null when there are fewer than two. */
function mistakeIds(questions, runs) {
  const last = runs.slice(0, 2);
  if (last.length < 2) return null;
  return wrongIn(questions, last);
}

/** services/mistakes.py wrong_in(): answered wrongly in at least one of the runs. */
function wrongIn(questions, runs) {
  const byId = new Map(questions.map((q) => [String(q.id), q]));
  const wrong = new Set();
  for (const run of runs) {
    for (const [id, idx] of Object.entries(run.answers || {})) {
      const q = byId.get(String(id));
      if (q && !(q.options[Number(idx)] && q.options[Number(idx)].isCorrect === true)) wrong.add(String(id));
    }
  }
  return wrong;
}

function shuffle(list, rng = Math.random) {
  const a = list.slice();
  for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rng() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
  return a;
}

function spread(list, k, rng) {
  const m = list.length;
  if (k >= m) return list.slice();
  return Array.from({ length: k }, (_, j) => { const lo = Math.floor(j * m / k), hi = Math.floor((j + 1) * m / k); return list[lo + Math.floor(rng() * (hi - lo))]; });
}

/** n questions: the least seen in earlier simulators first, spread over the whole test, shuffled. */
function pickQuestions(questions, n, counts, rng = Math.random) {
  if (questions.length <= n) return shuffle(questions, rng);
  const levels = new Map();
  for (const q of questions) { const c = counts.get(String(q.id)) || 0; if (!levels.has(c)) levels.set(c, []); levels.get(c).push(q); }
  const chosen = [];
  for (const c of [...levels.keys()].sort((a, b) => a - b)) {
    const need = n - chosen.length;
    if (need <= 0) break;
    chosen.push(...spread(levels.get(c), need, rng));
  }
  return shuffle(chosen, rng);
}

function seenCounts(simulatorRuns) {
  const counts = new Map();
  for (const run of simulatorRuns) for (const id of run.question_ids || []) counts.set(String(id), (counts.get(String(id)) || 0) + 1);
  return counts;
}

module.exports = { PASS_PERCENT, READY_CHOICES, scalesOf, score, mistakeIds, wrongIn, shuffle, pickQuestions, seenCounts };
