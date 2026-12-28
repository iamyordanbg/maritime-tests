'use strict';
/* The lighthouse screen: linking the computer and getting everything ready; then the window opens the website (main.js).
   All text is set with textContent (never innerHTML).
   The bridge window.maradtest (preload.js) is the only way to the program; every call answers {ok, data | error}. */
(function () {
  var bridge = window.maradtest;
  var t = I18N.t;
  var root = document.getElementById('app');

  var state = { status: null, errors: {}, error: '', busy: false, boot: null, version: '', move: null, renew: null, setup: null };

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
      err.info = res.info;
      throw err;
    }
    return res.data;
  }

  async function guarded(action) {
    state.error = '';
    try { return await action(); } catch (err) {
      if (err.status === 401) await loadStatus();
      state.error = errText(err.code);
      return null;
    } finally { render(); }
  }

  async function loadStatus() { state.status = await call(bridge.status); }

  // ---- link ----------------------------------------------------------------
  async function linkWith(code, confirmed) {
    if (state.busy) return;
    state.busy = true;
    state.move = null;
    var ok = await guarded(async function () {
      try { state.status = await call(bridge.link, code, !!confirmed); } catch (err) {
        if (err.code !== 'confirm_move') throw err;
        state.move = { code: code, label: err.info.label, left: err.info.left };          // another computer is in place: the user decides
        return false;
      }
      return true;
    });
    state.busy = false;
    if (!ok) { render(); return; }
    await syncAll();
  }

  async function continueLinked() { await syncAll(); }

  // While the lighthouse screen waits for a key, a key copied on the website is taken from the clipboard and linked at once.
  var clipTimer = null, lastClip = '', clipSeen = false;
  async function pollClipboard() {
    if (state.busy || state.boot || state.move || state.renew || state.setup) return;
    var res = await bridge.clipboardKey();
    if (!clipSeen) { clipSeen = true; lastClip = res.ok && res.data ? res.data : ''; return; }       // a key that was already there when the program opened is not taken
    if (!res.ok || !res.data || res.data === lastClip) return;
    lastClip = res.data;
    await linkWith(res.data);
  }
  function watchClipboard(on) {
    if (on && !clipTimer) { clipTimer = setInterval(pollClipboard, 1000); pollClipboard(); }
    if (!on && clipTimer) { clearInterval(clipTimer); clipTimer = null; }
  }

  function linkView() {
    var input = el('input', { cls: 'field', attrs: { type: 'text', maxlength: '40', autocomplete: 'off', spellcheck: 'false', placeholder: t('codePlaceholder'), 'aria-label': t('codeLabel') } });
    var submit = function () { linkWith(input.value); };
    input.addEventListener('keydown', function (e) { if (e.key === 'Enter') submit(); });
    var card = el('section', { cls: 'card' }, el('h1', { text: t('linkTitle') }), el('p', { text: t('linkSteps') }), input,
      el('button', { cls: 'btn solid', text: state.busy ? t('linking') : t('linkButton'), attrs: state.busy ? { disabled: 'disabled' } : {}, on: { click: submit } }),
      langButtons(function (lang) { call(bridge.setLang, lang); }));
    if (state.status.linked) {
      card.appendChild(el('button', { cls: 'btn ghost', text: state.error ? t('retry') : state.status.accountName ? t('continueAs', { name: state.status.accountName }) : t('continueLinked'), on: { click: continueLinked } }));
    }
    return screen(card);
  }

  /** One card on the lighthouse photo. */
  function screen(card) {
    if (state.error) card.appendChild(el('p', { cls: 'error', text: state.error, attrs: { role: 'alert' } }));
    return el('main', { cls: 'main link-main' }, el('div', { cls: 'brand', text: t('appName') }), el('p', { cls: 'link-tag', text: t('linkTag') }), card);
  }

  function moveView() {
    var m = state.move;
    return screen(el('section', { cls: 'card' }, el('h1', { text: t('moveTitle') }), el('p', { text: t('moveText', { label: m.label, left: m.left }) }),
      el('button', { cls: 'btn solid', text: t('moveButton'), on: { click: function () { linkWith(m.code, true); } } }),
      el('button', { cls: 'btn ghost', text: t('cancel'), on: { click: function () { state.move = null; render(); } } })));
  }

  // ---- first start: language and icon on the desktop -----------------------------------------------------
  function langButtons(onPick) {
    var row = el('div', { cls: 'langs', attrs: { role: 'group', 'aria-label': 'Language' } });
    [['bg', 'Български'], ['en', 'English']].forEach(function (l) {
      row.appendChild(el('button', { cls: 'lang' + (I18N.current() === l[0] ? ' on' : ''), text: l[1], attrs: { type: 'button', 'aria-pressed': String(I18N.current() === l[0]) },
        on: { click: function () { I18N.setLang(l[0]); if (onPick) onPick(l[0]); render(); } } }));
    });
    return row;
  }

  function setupView() {
    var box = el('input', { attrs: { type: 'checkbox', id: 'deskIcon' }, on: { change: function () { state.setup.icon = box.checked; } } });
    box.checked = state.setup.icon;
    return screen(el('section', { cls: 'card' }, el('h1', { text: t('setupTitle') }), langButtons(),
      el('label', { cls: 'check', attrs: { 'for': 'deskIcon' } }, box, el('span', { text: t('setupIcon') })),
      el('button', { cls: 'btn solid', text: t('setupDone'), on: { click: state.setup.done } })));
  }

  /** Shown once on a computer; everything else waits for it. */
  function firstSetup() {
    return new Promise(function (resolve) {
      state.setup = { icon: true, done: async function () {
        await guarded(function () { return call(bridge.setup, { lang: I18N.current(), icon: state.setup.icon }); });
        await loadStatus();
        if (!state.status.setupDone) return;
        state.setup = null;
        render();
        resolve();
      } };
      render();
    });
  }

  // ---- too long without a connection: internet, or the phone ---------------------------------------------
  async function openSite() { await guarded(function () { return call(bridge.openSite); }); }

  function renewView() {
    var r = state.renew;
    var card = el('section', { cls: 'card' }, el('h1', { text: t('renewTitle') }), el('p', { text: t('renewText') }),
      el('button', { cls: 'btn solid', text: t('retry'), on: { click: async function () { if (await guarded(function () { return call(bridge.refresh); })) await openSite(); } } }));
    if (r.possible) {
      var input = el('input', { cls: 'field', attrs: { type: 'text', maxlength: '14', autocomplete: 'off', spellcheck: 'false', placeholder: 'XXXXX XXXXX', 'aria-label': t('renewLabel') } });
      var submit = async function () { if (await guarded(function () { return call(bridge.renew, input.value); })) await openSite(); };
      input.addEventListener('keydown', function (e) { if (e.key === 'Enter') submit(); });
      card.appendChild(el('p', { text: t('renewPhone', { host: r.host }) }));
      card.appendChild(el('p', { cls: 'renew-code', text: r.code.slice(0, 4) + ' ' + r.code.slice(4) }));
      card.appendChild(input);
      card.appendChild(el('button', { cls: 'btn', text: t('renewButton'), on: { click: submit } }));
    }
    card.appendChild(el('button', { cls: 'btn ghost', text: t('renewBack'), on: { click: openSite } }));
    return screen(card);
  }

  // ---- opening: the lighthouse screen while the account and all its tests are brought up to date ----
  function bootView() {
    var b = state.boot;
    var fill = el('i');
    fill.style.width = (b.total ? Math.round((b.done / b.total) * 100) : 0) + '%';          // set from the script: the page forbids style attributes (CSP)
    var card = el('section', { cls: 'card' }, el('h1', { text: t('bootTitle') }),
      el('p', { text: b.total ? t('bootSync', { done: b.done, total: b.total }) : t('bootCheck') }), el('div', { cls: 'bar' }, fill));
    return screen(card);
  }

  function pause(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

  // Checks the account, then downloads every test that is missing or changed - the user never picks tests one by one.
  async function syncAll() {
    state.boot = { done: 0, total: 0 };
    state.error = '';
    render();
    var started = Date.now();
    try { state.status = await call(bridge.refresh); } catch (err) {
      if (err.status === 401) { await loadStatus(); state.error = errText(err.code); state.boot = null; render(); return; }
      state.error = errText(err.code);                      // offline: what is already on the computer still works
    }
    var todo = state.status.tests.filter(function (x) { return (!x.downloaded || x.updateAvailable) && x.access !== 'expired' && x.access !== 'clock'; });
    state.boot.total = todo.length + 1;             // + the pages of the website
    render();
    for (var i = 0; i < todo.length; i++) {
      try { state.status = await call(bridge.download, todo[i].id); } catch (err) {
        if (err.status === 401) { await loadStatus(); state.error = errText(err.code); state.boot = null; render(); return; }
        state.errors[todo[i].id] = errText(err.code);
      }
      state.boot.done++;
      render();
    }
    try { await call(bridge.syncSite); } catch (err) { /* offline: the copy that is here */ }
    if (Date.now() - started < 1500) await pause(1500 - (Date.now() - started));
    try { await call(bridge.openSite); state.error = ''; } catch (err) { state.error = errText(err.code); }
    state.boot = null;
    render();
  }

  function render() {
    var booting = !!state.boot;
    root.textContent = '';
    document.body.classList.add('on-link');
    watchClipboard(!booting && !state.renew && !state.setup);
    root.appendChild(booting ? bootView() : state.setup ? setupView() : state.move ? moveView() : state.renew ? renewView() : linkView());
    root.appendChild(el('div', { cls: 'build', text: 'v' + state.version }));
  }

  async function init() {
    var locale = await call(bridge.locale);
    state.version = await call(bridge.version);
    await loadStatus();
    I18N.setLang(state.status.lang || I18N.fromLocale(locale));
    bridge.onStatus(function (s) { state.status = s; if (!state.boot) render(); });
    var view = new URLSearchParams(window.location.search).get('view');
    if (!state.status.linked && state.status.endReason) state.error = errText(state.status.endReason);          // why the account is not here any more
    if (view === 'renew') state.renew = await call(bridge.renewInfo);
    if (!state.status.setupDone) await firstSetup();
    render();
    if (view === 'start') await syncAll();
    if (view === 'link') { var key = await call(bridge.takeKey); if (key) await linkWith(key); }
  }

  init();
}());
