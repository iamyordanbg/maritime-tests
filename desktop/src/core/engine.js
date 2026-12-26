'use strict';
/*
 * Running one test. The correct answers never leave this module: the screen gets questions WITHOUT them and asks
 * answer() for feedback. The pass mark is the same as on the server (the server counts again and decides):
 * a test needs 90 %; a simulator also passes with at most 10 % wrong answers.
 */
const crypto = require('node:crypto');

const MODES = ['test', 'mix', 'simulator'];

function shuffled(items, rng) {
  const a = items.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

function correctIndex(question) {
  return question.options.findIndex((o) => o.isCorrect === true);
}

function score(questions, answers, mode) {
  let right = 0;
  for (const q of questions) {
    const picked = answers[String(q.id)];
    if (Number.isInteger(picked) && q.options[picked] && q.options[picked].isCorrect) right += 1;
  }
  const total = questions.length;
  const percent = total > 0 ? Math.round((right / total) * 1000) / 10 : 0;
  const wrong = total - right;
  const passed = mode === 'simulator' ? (wrong <= Math.round(total * 0.1) || percent >= 90) : percent >= 90;
  return { score: right, total, percent, passed };
}

/** A new run. test = the downloaded payload; throws 'no_simulator' / 'no_questions' / 'bad_mode'. */
function createSession(test, mode, nowMs, rng = Math.random) {
  if (!MODES.includes(mode)) throw new Error('bad_mode');
  const all = (test.questions || []).filter((q) => correctIndex(q) >= 0);
  if (all.length === 0) throw new Error('no_questions');
  let questions = all;
  let limitSeconds = null;
  if (mode === 'mix') questions = shuffled(all, rng);
  if (mode === 'simulator') {
    if (!test.simulator) throw new Error('no_simulator');
    questions = shuffled(all, rng).slice(0, Math.min(test.simulator.questions, all.length));
    limitSeconds = test.simulator.minutes * 60;
  }
  return { id: crypto.randomUUID(), testId: test.id, title: test.title, mode, startedAt: nowMs, limitSeconds, questions, answers: {}, done: false };
}

/** What the screen may see: no isCorrect flags. */
function publicView(session) {
  return {
    sessionId: session.id, testId: session.testId, title: session.title, mode: session.mode, limitSeconds: session.limitSeconds,
    questions: session.questions.map((q) => ({
      id: q.id, question: q.question, imageRef: q.imageRef || null,
      options: q.options.map((o) => ({ letter: o.letter, text: o.text, imageRef: o.imageRef || null })),
    })),
  };
}

/** Records an answer. Practice modes lock the first choice and show the right answer; the simulator can still change it. */
function answer(session, questionId, optionIndex) {
  if (session.done) throw new Error('session_finished');
  const q = session.questions.find((x) => x.id === questionId);
  if (!q || !Number.isInteger(optionIndex) || !q.options[optionIndex]) throw new Error('bad_answer');
  const key = String(q.id);
  if (session.mode === 'simulator') {
    session.answers[key] = optionIndex;
    return { locked: false };
  }
  if (session.answers[key] === undefined) session.answers[key] = optionIndex;
  const picked = session.answers[key];
  return { locked: true, picked, correct: !!q.options[picked].isCorrect, correctIndex: correctIndex(q) };
}

/** Ends the run -> { result (what is saved and sent), review (for the screen) }. */
function finish(session, nowMs) {
  if (session.done) throw new Error('session_finished');
  session.done = true;
  const s = score(session.questions, session.answers, session.mode);
  let duration = Math.max(0, Math.round((nowMs - session.startedAt) / 1000));
  if (session.limitSeconds !== null) duration = Math.min(duration, session.limitSeconds);
  const result = {
    client_id: crypto.randomUUID(), test_id: session.testId, title: session.title, test_type: session.mode,
    answers: session.answers, question_ids: session.mode === 'test' ? [] : session.questions.map((q) => q.id),
    duration, taken_at: new Date(nowMs).toISOString().replace(/\.\d{3}Z$/, 'Z'),
    score: s.score, total: s.total, percent: s.percent, passed: s.passed, status: 'pending',
  };
  const review = session.questions.map((q) => ({
    id: q.id, question: q.question, imageRef: q.imageRef || null,
    options: q.options.map((o) => ({ letter: o.letter, text: o.text, imageRef: o.imageRef || null })),
    selected: Number.isInteger(session.answers[String(q.id)]) ? session.answers[String(q.id)] : null, correctIndex: correctIndex(q),
  }));
  return { result, review };
}

module.exports = { MODES, createSession, publicView, answer, finish, score };
