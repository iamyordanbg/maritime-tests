'use strict';
/* Screens of the program. All text is set with textContent (never innerHTML) because question texts come from the server.
   The bridge window.maradtest (preload.js) is the only way to the program; every call answers {ok, data | error}. */
(function () {
  var bridge = window.maradtest;
  var t = I18N.t;
  var root = document.getElementById('app');

  var state = {
    view: 'library', status: null, history: [], progress: {}, errors: {}, error: '', busy: false, refreshing: false,
    session: null, outcome: null, updateReady: false, version: '', imageCache: {},
  };
  var timer = null;

  // ---- helpers -----------------------------------------------------------
  function el(tag, props) {
    var node = document.createElement(tag);
    var p = props || {};
    if (p.cls) node.className = p.cls;
    if (p.text !== undefined) node.textContent = p.text;
    if (p.attrs) Object.keys(p.attrs).forEach(function (k) { node.setAttribute(k, p.attrs[k]); });
    if (p.on) Object.keys(p.on).forEach(function (k) { node.addEventListener(k, p.on[k]); });
    for (var i = 2; i < arguments.length; i++) { if (arguments[i]) node.appendChild(arguments[i]); }
    return node;
  }

  function fmtDate(iso, withTime) {
    var d = new Date(iso);
    var loc = I18N.current() === 'bg' ? 'bg-BG' : 'en-GB';
    return withTime ? d.toLocaleString(loc) : d.toLocaleDateString(loc);
  }

  function errText(code) {
    var texts = I18N.TEXT[I18N.current()];
    return texts['err_' + code] !== undefined ? t('err_' + code) : t('err_generic');
  }

  async function call(fn) {
    var args = Array.prototype.slice.call(arguments, 1);
    var res = await fn.apply(null, args);
    if (!res.ok) {
      var err = new Error(res.error);
      err.code = res.error;
      err.status = res.status;
      throw err;
    }
    return res.data;
  }

  async function guarded(action) {
    state.error = '';
    try { return await action(); } catch (err) {
      if (err.status === 401) { await loadStatus(); state.view = 'link'; }
      state.error = errText(err.code);
      return null;
    } finally { render(); }
  }

  async function loadStatus() { state.status = await call(bridge.status); }

  function confirmBox(text, yesLabel, noLabel) {
    return new Promise(function (resolve) {
      var done = function (v) { overlay.remove(); document.removeEventListener('keydown', onKey); resolve(v); };
      var onKey = function (e) { if (e.key === 'Escape') done(false); };
      var yes = el('button', { cls: 'btn solid', text: yesLabel, on: { click: function () { done(true); } } });
      var overlay = el('div', { cls: 'overlay' }, el('div', { cls: 'panel', attrs: { role: 'alertdialog', 'aria-modal': 'true' } },
        el('p', { text: text }),
        el('div', { cls: 'row' }, el('button', { cls: 'btn ghost', text: noLabel, on: { click: function () { done(false); } } }), yes)));
      document.addEventListener('keydown', onKey);
      document.body.appendChild(overlay);
      yes.focus();
    });
  }

  function loadImage(img, testId, ref) {
    var key = testId + ':' + ref;
    if (state.imageCache[key]) { img.src = state.imageCache[key]; return; }
    bridge.image(testId, ref).then(function (res) {
      if (res.ok && res.data) { state.imageCache[key] = res.data; img.src = res.data; }
    });
  }

  function picture(testId, ref, cls) {
    if (!ref) return null;
    var img = el('img', { cls: cls, attrs: { alt: '' } });
    loadImage(img, testId, ref);
    return img;
  }

  // ---- shell ---------------------------------------------------------------
  function header() {
    var s = state.status;
    var tabs = ['library', 'history', 'settings'].map(function (v) {
      return el('button', { cls: 'tab', text: t(v), attrs: v === state.view ? { 'aria-current': 'page' } : {}, on: { click: function () { go(v); } } });
    });
    var sync = el('div', { cls: 'sync' });
    if (s.pending > 0) sync.appendChild(el('span', { cls: 'chip', text: t('pending', { n: s.pending }) }));
    else sync.appendChild(el('span', { cls: 'small', text: t('online') }));
    sync.appendChild(el('button', { cls: 'btn ghost', text: state.refreshing ? t('refreshing') : t('refresh'), attrs: state.refreshing ? { disabled: 'disabled' } : {}, on: { click: refresh } }));
    return el('header', { cls: 'top' }, el('span', { cls: 'brand', text: t('appName') }), el('nav', { cls: 'tabs' }, tabs[0], tabs[1], tabs[2]), el('span', { cls: 'spacer' }), sync);
  }

  function banners() {
    var box = el('div', { cls: 'main flush' });
    if (state.updateReady) box.appendChild(el('div', { cls: 'note row between' }, el('span', { text: t('updateReady') }), el('button', { cls: 'btn solid', text: t('restart'), on: { click: function () { bridge.installUpdate(); } } })));
    if (state.status.clockProblem) box.appendChild(el('div', { cls: 'note', text: t('clockWarn') }));
    if (state.error) box.appendChild(el('div', { cls: 'error', text: state.error, attrs: { role: 'alert' } }));
    return box.childNodes.length ? box : null;
  }

  async function go(view) {
    state.view = view;
    state.error = '';
    if (view === 'history') state.history = await call(bridge.history);
    render();
  }

  async function refresh() {
    state.refreshing = true;
    render();
    await guarded(async function () { state.status = await call(bridge.refresh); });
    state.refreshing = false;
    render();
  }

  // ---- link ----------------------------------------------------------------
  function linkView() {
    var input = el('input', { cls: 'field', attrs: { type: 'text', maxlength: '40', autocomplete: 'off', spellcheck: 'false', placeholder: t('codePlaceholder'), 'aria-label': t('codeLabel') } });
    var submit = async function () {
      state.busy = true;
      var ok = await guarded(async function () { state.status = await call(bridge.link, input.value); state.view = 'library'; return true; });
      state.busy = false;
      if (!ok) render();
    };
    input.addEventListener('keydown', function (e) { if (e.key === 'Enter') submit(); });
    var card = el('section', { cls: 'card' }, el('h1', { text: t('linkTitle') }), el('p', { text: t('linkSteps') }), input,
      el('button', { cls: 'btn solid', text: state.busy ? t('linking') : t('linkButton'), attrs: state.busy ? { disabled: 'disabled' } : {}, on: { click: submit } }));
    if (state.error) card.appendChild(el('p', { cls: 'error', text: state.error, attrs: { role: 'alert' } }));
    return el('main', { cls: 'main' }, el('div', { cls: 'brand', text: t('appName') }), card);
  }

  // ---- library -------------------------------------------------------------
  function testCard(test) {
    var kind = test.category === 'engine' ? t('kindEngine') : t('kindDeck');
    var access = test.access;
    var card = el('article', { cls: 'card' }, el('h2', { text: test.title }),
      el('p', { cls: 'small', text: kind + ' · ' + test.level + ' · ' + t('questions', { n: test.questionCount }) }),
      el('p', { cls: 'small', text: t('validUntil', { d: fmtDate(test.validUntil) }) + ' · ' + t('attempts', { n: test.attemptsLeft }) }));
    var chips = el('div', { cls: 'row' });
    chips.appendChild(el('span', { cls: 'chip' + (test.downloaded ? ' ok' : ''), text: test.downloaded ? t('downloaded') : t('notDownloaded') }));
    if (test.updateAvailable) chips.appendChild(el('span', { cls: 'chip', text: t('updateAvailable') }));
    if (access !== 'ok') chips.appendChild(el('span', { cls: 'chip bad', text: t('access_' + access) }));
    card.appendChild(chips);

    var prog = state.progress[test.id];
    if (prog) {
      var pct = prog.total ? Math.round((prog.done / prog.total) * 100) : 0;
      card.appendChild(el('p', { cls: 'small', text: t('downloading', { done: prog.done, total: prog.total }) }));
      var fill = el('i');
      fill.style.width = pct + '%';            // set from the script: the page forbids style attributes (CSP)
      card.appendChild(el('div', { cls: 'bar' }, fill));
    }
    if (state.errors[test.id]) card.appendChild(el('p', { cls: 'error', text: state.errors[test.id], attrs: { role: 'alert' } }));

    var actions = el('div', { cls: 'row' });
    var busy = !!prog;
    var dl = function () { downloadTest(test.id); };
    if (!test.downloaded && access !== 'expired' && access !== 'clock') actions.appendChild(el('button', { cls: 'btn solid', text: t('download'), attrs: busy ? { disabled: 'disabled' } : {}, on: { click: dl } }));
    if (test.downloaded && test.updateAvailable && access !== 'expired') actions.appendChild(el('button', { cls: 'btn', text: t('update'), attrs: busy ? { disabled: 'disabled' } : {}, on: { click: dl } }));
    if (test.downloaded && access === 'ok') {
      [['test', 'modeTest'], ['mix', 'modeMix']].concat(test.simulator ? [['simulator', 'modeSimulator']] : []).forEach(function (m) {
        actions.appendChild(el('button', { cls: 'btn solid', text: t(m[1]), on: { click: function () { startTest(test.id, m[0]); } } }));
      });
    }
    if (test.downloaded) actions.appendChild(el('button', { cls: 'btn ghost', text: t('remove'), on: { click: function () { removeTest(test.id); } } }));
    if (actions.childNodes.length) card.appendChild(actions);
    return card;
  }

  async function downloadTest(id) {
    state.progress[id] = { done: 0, total: 0 };
    delete state.errors[id];
    render();
    try { state.status = await call(bridge.download, id); } catch (err) {
      if (err.status === 401) { await loadStatus(); state.view = 'link'; }
      state.errors[id] = errText(err.code);
    }
    delete state.progress[id];
    render();
  }

  async function removeTest(id) { await guarded(async function () { state.status = await call(bridge.remove, id); }); }

  function libraryView() {
    var main = el('main', { cls: 'main' });
    var b = banners();
    if (b) main.appendChild(b);
    if (state.status.tests.length === 0) main.appendChild(el('div', { cls: 'note', text: t('noTests') }));
    var grid = el('section', { cls: 'grid' });
    state.status.tests.forEach(function (test) { grid.appendChild(testCard(test)); });
    main.appendChild(grid);
    return main;
  }

  // ---- solving -------------------------------------------------------------
  async function startTest(id, mode) {
    var view = await guarded(function () { return call(bridge.start, id, mode); });
    if (!view) return;
    state.session = { view: view, index: 0, feedback: {}, picked: {}, endsAt: view.limitSeconds ? Date.now() + view.limitSeconds * 1000 : null };
    state.view = 'session';
    state.outcome = null;
    clearInterval(timer);
    if (state.session.endsAt) timer = setInterval(tick, 1000);
    render();
  }

  function remaining() { return Math.max(0, Math.round((state.session.endsAt - Date.now()) / 1000)); }

  function fmtClock(sec) {
    var m = Math.floor(sec / 60), s = sec % 60;
    return m + ':' + (s < 10 ? '0' : '') + s;
  }

  function tick() {
    var node = document.getElementById('clock');
    if (!state.session || !state.session.endsAt) return;
    var left = remaining();
    if (node) node.textContent = t('timeLeft', { t: fmtClock(left) });
    if (left <= 0) finishTest();
  }

  async function pick(q, index) {
    var s = state.session;
    if (s.view.mode === 'simulator') {
      s.picked[q.id] = index;
      await guarded(function () { return call(bridge.answer, s.view.sessionId, q.id, index); });
      return;
    }
    if (s.feedback[q.id]) return;
    var fb = await guarded(function () { return call(bridge.answer, s.view.sessionId, q.id, index); });
    if (fb) { s.feedback[q.id] = fb; s.picked[q.id] = fb.picked; render(); }
  }

  function optionButton(q, o, i) {
    var s = state.session;
    var fb = s.feedback[q.id];
    var cls = 'option';
    if (fb) { if (i === fb.correctIndex) cls += ' right'; else if (i === fb.picked) cls += ' wrong'; } else if (s.picked[q.id] === i) cls += ' picked';
    var btn = el('button', { cls: cls, attrs: { type: 'button', 'aria-pressed': s.picked[q.id] === i ? 'true' : 'false' }, on: { click: function () { pick(q, i); } } },
      el('span', { cls: 'letter', text: o.letter }), el('span', { text: o.text }));
    var img = picture(s.view.testId, o.imageRef, '');
    if (img) btn.appendChild(img);
    return btn;
  }

  function sessionView() {
    var s = state.session;
    var q = s.view.questions[s.index];
    var last = s.index === s.view.questions.length - 1;
    var head = el('div', { cls: 'row between' }, el('h2', { text: s.view.title }), el('div', { cls: 'row' }, el('button', { cls: 'btn ghost', text: t('abort'), on: { click: askAbort } }), s.endsAt ? el('span', { cls: 'chip', text: t('timeLeft', { t: fmtClock(remaining()) }), attrs: { id: 'clock' } }) : null));
    var opts = el('div', { cls: 'options' });
    q.options.forEach(function (o, i) { opts.appendChild(optionButton(q, o, i)); });
    var nav = el('div', { cls: 'row between' },
      el('button', { cls: 'btn ghost', text: t('previous'), attrs: s.index === 0 ? { disabled: 'disabled' } : {}, on: { click: function () { s.index -= 1; render(); } } }),
      el('div', { cls: 'row' },
        last || s.view.mode === 'simulator' ? el('button', { cls: 'btn' + (last ? ' solid' : ''), text: t('finish'), on: { click: askFinish } }) : null,
        last ? null : el('button', { cls: 'btn solid', text: t('next'), on: { click: function () { s.index += 1; render(); } } })));
    var card = el('section', { cls: 'card' }, el('p', { cls: 'small', text: t('question', { i: s.index + 1, n: s.view.questions.length }) }), el('p', { cls: 'q-text', text: q.question }));
    var img = picture(s.view.testId, q.imageRef, 'q-image');
    if (img) card.appendChild(img);
    card.appendChild(opts);
    return el('main', { cls: 'main' }, head, card, nav);
  }

  async function askAbort() {
    if (!(await confirmBox(t('abortAsk'), t('abortYes'), t('finishNo')))) return;
    var s = state.session;
    clearInterval(timer);
    state.session = null;
    state.view = 'library';
    await call(bridge.abort, s.view.sessionId);
    render();
  }

  async function askFinish() {
    if (await confirmBox(t('finishAsk'), t('finishYes'), t('finishNo'))) finishTest();
  }

  async function finishTest() {
    var s = state.session;
    if (!s) return;
    clearInterval(timer);
    state.session = null;
    state.view = 'library';                    // nothing may draw the finished run again while the result is being saved
    var out = await guarded(function () { return call(bridge.finish, s.view.sessionId); });
    if (out) { out.testId = s.view.testId; state.outcome = out; state.view = 'result'; await loadStatus(); }
    render();
  }

  function resultView() {
    var o = state.outcome;
    var r = o.result;
    var main = el('main', { cls: 'main' });
    main.appendChild(el('section', { cls: 'card' },
      el('p', { cls: 'score', text: r.percent + '%' }),
      el('span', { cls: 'chip ' + (r.passed ? 'ok' : 'bad'), text: r.passed ? t('passed') : t('failed') }),
      el('p', { text: t('scoreLine', { s: r.score, t: r.total }) }),
      el('p', { cls: 'small', text: t('status_' + r.status) }),
      el('button', { cls: 'btn solid', text: t('backToLibrary'), on: { click: function () { state.view = 'library'; render(); } } })));
    var review = el('section', { cls: 'card' }, el('h2', { text: t('review') }));
    o.review.forEach(function (q, n) {
      var picked = q.selected === null ? t('notAnswered') : q.options[q.selected].letter + '. ' + q.options[q.selected].text;
      var right = q.options[q.correctIndex];
      var ok = q.selected === q.correctIndex;
      var item = el('div', { cls: 'review-item' }, el('strong', { text: (n + 1) + '. ' + q.question }));
      var img = picture(o.testId, q.imageRef, 'q-image');
      if (img) item.appendChild(img);
      item.appendChild(el('span', { cls: ok ? '' : 'error', text: t('yourAnswer') + ': ' + picked }));
      if (!ok) item.appendChild(el('span', { text: t('correctAnswer') + ': ' + right.letter + '. ' + right.text }));
      review.appendChild(item);
    });
    main.appendChild(review);
    return main;
  }

  // ---- history and settings --------------------------------------------------
  function historyView() {
    var card = el('section', { cls: 'card' }, el('h1', { text: t('history') }));
    if (state.history.length === 0) card.appendChild(el('p', { text: t('noHistory') }));
    var table = el('div', { cls: 'table' });
    state.history.forEach(function (h) {
      table.appendChild(el('div', { cls: 'tr' },
        el('span', { cls: 'small', text: fmtDate(h.takenAt, true) }),
        el('span', {}, el('strong', { text: h.title }), el('br'), el('span', { cls: 'small', text: t('mode' + h.type.charAt(0).toUpperCase() + h.type.slice(1)) + ' · ' + t('status_' + h.status) })),
        el('span', { cls: 'chip ' + (h.passed ? 'ok' : 'bad'), text: h.percent + '%' })));
    });
    card.appendChild(table);
    return el('main', { cls: 'main' }, card);
  }

  function settingsView() {
    var s = state.status;
    var select = el('select', { cls: 'field', attrs: { 'aria-label': t('language') }, on: { change: async function (e) {
      await guarded(async function () { state.status = await call(bridge.setLang, e.target.value); I18N.setLang(e.target.value); });
    } } });
    [['bg', 'Български'], ['en', 'English']].forEach(function (l) {
      select.appendChild(el('option', { text: l[1], attrs: Object.assign({ value: l[0] }, I18N.current() === l[0] ? { selected: 'selected' } : {}) }));
    });
    var card = el('section', { cls: 'card' }, el('h1', { text: t('settings') }),
      el('p', { text: t('linkedComputer') + ': ' + (s.label || '') }),
      s.issuedAt ? el('p', { cls: 'small', text: t('lastSync', { d: fmtDate(s.issuedAt, true) }) }) : null,
      el('label', { cls: 'small', text: t('language') }), select,
      el('div', { cls: 'row' }, el('button', { cls: 'btn ghost', text: t('unlink'), on: { click: askUnlink } })),
      el('p', { cls: 'small', text: t('version', { v: state.version }) }));
    return el('main', { cls: 'main' }, card);
  }

  async function askUnlink() {
    if (!(await confirmBox(t('unlinkAsk'), t('unlink'), t('cancel')))) return;
    await guarded(async function () { state.status = await call(bridge.unlink); state.view = 'link'; });
  }

  // ---- render ----------------------------------------------------------------
  function render() {
    var s = state.status;
    var views = { link: linkView, library: libraryView, history: historyView, settings: settingsView, session: sessionView, result: resultView };
    var view = !s.linked ? 'link' : state.view;
    state.view = view;
    var scroll = document.scrollingElement ? document.scrollingElement.scrollTop : 0;
    root.textContent = '';
    if (view !== 'link' && view !== 'session') root.appendChild(header());
    if (view === 'result' || view === 'history' || view === 'settings') { var b = banners(); if (b) { root.appendChild(el('div', { cls: 'main' }, b)); } }
    root.appendChild(views[view]());
    if (document.scrollingElement) document.scrollingElement.scrollTop = scroll;
  }

  async function init() {
    var locale = await call(bridge.locale);
    state.version = await call(bridge.version);
    await loadStatus();
    I18N.setLang(state.status.lang || I18N.fromLocale(locale));
    state.view = state.status.linked ? 'library' : 'link';
    bridge.onStatus(function (s) { state.status = s; if (state.view !== 'session') render(); });
    bridge.onProgress(function (p) { state.progress[p.id] = { done: p.done, total: p.total }; if (state.view === 'library') render(); });
    bridge.onUpdateReady(function () { state.updateReady = true; if (state.view !== 'session') render(); });
    render();
  }

  init();
}());
