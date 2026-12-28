'use strict';
/* The lighthouse screen: linking the computer and getting everything ready; then the window opens the website (main.js).
   All text is set with textContent (never innerHTML).
   The bridge window.maradtest (preload.js) is the only way to the program; every call answers {ok, data | error}. */
(function () {
  var bridge = window.maradtest;
  var t = I18N.t;
  var root = document.getElementById('app');

  var state = { status: null, errors: {}, error: '', busy: false, boot: null, version: '' };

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
  async function linkWith(code) {
    state.busy = true;
    var ok = await guarded(async function () { state.status = await call(bridge.link, code); return true; });
    state.busy = false;
    if (!ok) { render(); return; }
    await syncAll();
  }

  async function continueLinked() { await syncAll(); }

  // While the lighthouse screen waits for a key, a key copied on the website is taken from the clipboard and linked at once.
  var clipTimer = null, lastClip = '', clipSeen = false;
  async function pollClipboard() {
    if (state.busy || state.boot) return;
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
      el('button', { cls: 'btn solid', text: state.busy ? t('linking') : t('linkButton'), attrs: state.busy ? { disabled: 'disabled' } : {}, on: { click: submit } }));
    if (state.status.linked) {
      card.appendChild(el('button', { cls: 'btn ghost', text: state.error ? t('retry') : state.status.accountName ? t('continueAs', { name: state.status.accountName }) : t('continueLinked'), on: { click: continueLinked } }));
    }
    if (state.error) card.appendChild(el('p', { cls: 'error', text: state.error, attrs: { role: 'alert' } }));
    return el('main', { cls: 'main link-main' }, el('div', { cls: 'brand', text: t('appName') }), el('p', { cls: 'link-tag', text: t('linkTag') }), card);
  }

  // ---- opening: the lighthouse screen while the account and all its tests are brought up to date ----
  function bootView() {
    var b = state.boot;
    var fill = el('i');
    fill.style.width = (b.total ? Math.round((b.done / b.total) * 100) : 0) + '%';          // set from the script: the page forbids style attributes (CSP)
    var card = el('section', { cls: 'card' }, el('h1', { text: t('bootTitle') }),
      el('p', { text: b.total ? t('bootSync', { done: b.done, total: b.total }) : t('bootCheck') }), el('div', { cls: 'bar' }, fill));
    return el('main', { cls: 'main link-main' }, el('div', { cls: 'brand', text: t('appName') }), el('p', { cls: 'link-tag', text: t('linkTag') }), card);
  }

  function pause(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

  // Checks the account, then downloads every test that is missing or changed - the user never picks tests one by one.
  async function syncAll() {
    state.boot = { done: 0, total: 0 };
    state.error = '';
    render();
    var started = Date.now();
    try { state.status = await call(bridge.refresh); } catch (err) {
      if (err.status === 401) { await loadStatus(); state.boot = null; render(); return; }
      state.error = errText(err.code);                      // offline: what is already on the computer still works
    }
    var todo = state.status.tests.filter(function (x) { return (!x.downloaded || x.updateAvailable) && x.access !== 'expired' && x.access !== 'clock'; });
    state.boot.total = todo.length + 1;             // + the pages of the website
    render();
    for (var i = 0; i < todo.length; i++) {
      try { state.status = await call(bridge.download, todo[i].id); } catch (err) {
        if (err.status === 401) { await loadStatus(); state.boot = null; render(); return; }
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
    watchClipboard(!booting);
    root.appendChild(booting ? bootView() : linkView());
    root.appendChild(el('div', { cls: 'build', text: 'v' + state.version }));
  }

  async function init() {
    var locale = await call(bridge.locale);
    state.version = await call(bridge.version);
    await loadStatus();
    I18N.setLang(state.status.lang || I18N.fromLocale(locale));
    bridge.onStatus(function (s) { state.status = s; if (!state.boot) render(); });
    render();
  }

  init();
}());
