'use strict';
/* The real program (Electron) against the real Flask server, next to the website in a browser:
   every page must be the same with internet, and still work (and be the same page) after the server is gone.
   Run: NODE_PATH=$(npm root -g) xvfb-run -a -s "-screen 0 1600x1000x24" node test/app.e2e.js [folder for screenshots]   (needs playwright) */
const { _electron: electron, chromium } = require('playwright');
const { spawn } = require('node:child_process');
const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');


const ROOT = path.join(__dirname, '..');
const OUT = process.argv[2] || fs.mkdtempSync(path.join(os.tmpdir(), 'shots-'));
const PORT = 5700 + Math.floor(Math.random() * 200);
const ORIGIN = `http://127.0.0.1:${PORT}`;
const W = 1280, H = 800;
const FA = process.env.FA_DIR;                          // Font Awesome 6.4.0 (npm) when the CDN cannot be reached
const FA_URL = 'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/';
let failed = 0;
const ok = (c, m) => { console.log((c ? 'OK   ' : 'FAIL ') + m); if (!c) failed += 1; };
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

function serve(db, ...rest) {
  const p = spawn('python3', ['-I', '-W', 'ignore', path.join(__dirname, 'e2e_server.py'), String(PORT), db, '40', ...rest], { stdio: ['ignore', 'pipe', 'pipe'] });
  p.log = ''; p.stderr.on('data', (d) => { p.log += d; });
  return new Promise((resolve, reject) => {
    let b = '';
    p.stdout.on('data', (d) => { b += d; const m = b.match(/READY (.*)\n/); if (m) resolve({ p, info: JSON.parse(m[1]) }); });
    p.on('exit', () => reject(new Error(p.log.slice(-1500))));
  });
}
const stop = (srv) => new Promise((r) => { srv.p.removeAllListeners('exit'); srv.p.on('exit', r); srv.p.kill('SIGKILL'); });

/** What the user sees and can press, without what changes by itself (times, the canvas logo). */
const describe = () => {
  const out = [];
  const clock = document.getElementById('smUsageUtcClock'); if (clock) clock.style.display = 'none';       // its width changes with the seconds and moves the row
  const walk = (n) => {
    for (const c of n.children) {
      if (['SCRIPT', 'STYLE', 'CANVAS', 'LINK'].includes(c.tagName) || c.matches('.page-scene, .dash-header-actions, .mhdr') || ['headerGreeting', 'smUsageUtcClock'].includes(c.id)) continue;          // a random greeting, a running clock
      const r = c.getBoundingClientRect();
      const s = getComputedStyle(c);
      const own = [...c.childNodes].filter((x) => x.nodeType === 3).map((x) => x.textContent.replace(/\u00ad/g, '').trim()).filter(Boolean).join('|');          // the word breaks wait for the next version of the program
      if (r.width && s.visibility !== 'hidden') out.push([c.tagName, c.id, c.getAttribute('class') || '', own, Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height), s.color, s.backgroundColor, s.fontSize, s.fontWeight, s.fontFamily, s.borderRadius, c.getAttribute('data-on-click') || '', c.getAttribute('href') || ''].join(' ~ '));
      walk(c);
    }
  };
  walk(document.body);
  return out;
};

(async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'maradtest-app-'));
  const db = path.join(dir, 's.db');
  let srv = await serve(db);
  const { info } = srv;
  const T = info.test_id;
  const ud = path.join(dir, 'ud');
  if (FA) {                                                   // the icon font as if it had been fetched from the CDN
    const cache = path.join(ud, 'web-cache');
    fs.mkdirSync(cache, { recursive: true });
    const put = (rel, type) => { const f = path.join(cache, crypto.createHash('sha256').update(FA_URL + rel).digest('hex')); fs.copyFileSync(path.join(FA, rel), f); fs.writeFileSync(`${f}.json`, JSON.stringify({ 'content-type': type, 'access-control-allow-origin': '*' })); };
    put('css/all.min.css', 'text/css'); for (const f of ['fa-solid-900', 'fa-regular-400', 'fa-brands-400']) put(`webfonts/${f}.woff2`, 'font/woff2');
  }
  const env = { ...process.env, MARADTEST_SERVER_URL: ORIGIN };
  delete env.NODE_OPTIONS;
  const launch = (data, machine) => electron.launch({ executablePath: path.join(ROOT, 'node_modules/electron/dist/electron'), args: ['--no-sandbox', '--password-store=basic', `--user-data-dir=${data}`, ROOT], env: { ...env, MARADTEST_TEST_MACHINE: machine.repeat(64) } });
  let app = await launch(ud, 'a');
  app.process().stderr.on('data', (d) => { const s = String(d); if (/offline page|Error:/.test(s) && !/dbus|ERROR:/.test(s)) console.log('MAIN', s.trim().slice(0, 600)); });
  let win = await app.firstWindow();
  const errors = [];
  win.on('pageerror', (e) => errors.push(`${win.url()} ${e.message}`));
  await app.evaluate(({ BrowserWindow }, s) => { BrowserWindow.getAllWindows()[0].setContentSize(s[0], s[1]); }, [W, H]);

  // ---- the website in a browser, same account -------------------------------------------------------------
  const browser = await chromium.launch({ ignoreDefaultArgs: ['--hide-scrollbars'] });
  const bctx = await browser.newContext({ viewport: { width: W, height: H } });
  if (FA) await bctx.route(`${FA_URL}**`, (r) => r.fulfill({ path: path.join(FA, r.request().url().slice(FA_URL.length)), headers: { 'access-control-allow-origin': '*' } }));
  await bctx.addCookies([{ name: 'landing_lang', value: 'bg', url: ORIGIN }]);
  const site = await bctx.newPage();
  await bctx.request.post(`${ORIGIN}/login`, { form: { email: 'e2e@test.bg', password: 'x' }, headers: { 'X-Requested-With': 'XMLHttpRequest' } });

  // ---- linking ----------------------------------------------------------------------------------------------
  await win.waitForSelector('input.field');
  await app.evaluate(({ session }, o) => session.defaultSession.cookies.set({ url: o, name: 'landing_lang', value: 'bg', expirationDate: Date.now() / 1000 + 1e6 }), ORIGIN);
  // first start against a server without the addresses of this program: the reason and a button, never an empty window
  fs.writeFileSync(`${db}.old`, '');
  await win.fill('input.field', info.code); await win.keyboard.press('Enter');
  await win.waitForSelector('p.error', { timeout: 40000 });
  await win.screenshot({ path: path.join(OUT, 'server-not-ready-app.png') });
  ok(/not ready|не е готов/.test(await win.textContent('p.error')) && await win.isVisible('.btn.ghost'), 'server not ready: the lighthouse screen says so and offers another try');
  fs.unlinkSync(`${db}.old`);
  await win.click('.btn.ghost');
  await win.waitForURL(`${ORIGIN}/dashboard`, { timeout: 40000 });
  ok(true, 'linked with a key; the window opens the website');
  const bars = () => app.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows()[0].isFullScreen());
  await pause(800); ok(await bars(), 'the website fills the screen, without a title bar');
  await win.click('#sidebarLogo'); await win.waitForFunction(() => /^v\d/.test(document.getElementById('programVersion').textContent)); await win.screenshot({ path: path.join(OUT, 'program-menu.png') });
  ok(await win.isVisible('#programMenu') && (await win.textContent('#programVersion')) === `v${require('../src/version.json').version}`, 'the menu on the logo: version, Minimize, Close');
  await win.keyboard.press('Escape'); ok(!(await win.isVisible('#programMenu')), 'Escape closes it');
  await app.evaluate(({ BrowserWindow }) => { const w = BrowserWindow.getAllWindows()[0]; global.asked = []; w.minimize = () => global.asked.push('minimize'); global.realClose = w.close; w.close = () => global.asked.push('close'); });
  for (const what of ['minimize', 'close']) { await win.click('#sidebarLogo'); await win.click(`#programMenu [data-on-click*="${what}"]`); await pause(300); }
  ok((await app.evaluate(() => global.asked.join())) === 'minimize,close', 'its buttons reach the window'); await app.evaluate(({ BrowserWindow }) => { const w = BrowserWindow.getAllWindows()[0]; delete w.minimize; delete w.close; });
  await win.click('#sidebarLogo'); await win.click('#programAsWindow'); await pause(900); ok(!(await bars()), 'Show as a window: the title bar is back');
  await win.goto(`${ORIGIN}/history`); await pause(900); ok(!(await bars()), 'and stays on the next page'); await win.click('#sidebarLogo'); await win.waitForSelector('#programFull', { state: 'visible' }); await win.screenshot({ path: path.join(OUT, 'program-menu-window.png') });
  ok(!(await win.isVisible('#programAsWindow')), 'the menu offers Full screen then'); await win.click('#programFull'); await pause(900); ok(await bars(), 'Full screen: without the title bar again');
  const lighthouse = (p) => p.evaluate(() => { const b = document.querySelector('.page-scene .beam'), i = document.querySelector('.page-scene .lh-photo'); return !!b && getComputedStyle(b).animationName === 'beamSweep' && b.naturalWidth > 0 && i.naturalWidth > 0; });
  await win.waitForTimeout(500);
  ok(await lighthouse(win) && (await (async () => { await site.goto(`${ORIGIN}/dashboard`); return lighthouse(site); })()), 'the lighthouse with its turning beam is behind the pages of the program and of the website');
  ok(await win.evaluate(() => window.maradtest === undefined), 'the pages of the website have no door to the program');

  const settle = async (p) => { await p.waitForLoadState('load'); await p.waitForTimeout(900); };
  const both = async (url, name, act) => {
    for (const p of [site, win]) { await p.goto(ORIGIN + url).catch((e) => { throw new Error(`${name}: ${e.message}`); }); await settle(p); if (p === site) { await p.addStyleTag({ content: fs.readFileSync(path.join(ROOT, '../app/static/css/program.css'), 'utf8') + '.pm-row[data-pref-switch="test_order"] { display: none !important; } .pm-row[data-pref-switch="test_order"] + .pm-row { border-top: 0 !important; }' }); await p.waitForTimeout(200); }          // compared without the parts the program does not have
      await p.mouse.move(640, 1); if (act) { await act(p); await p.waitForTimeout(600); } await p.waitForTimeout(700); }          // the pointer away from everything that lights up
    const [a, b] = [await site.evaluate(describe), await win.evaluate(describe)];
    const diff = []; for (let i = 0; i < Math.max(a.length, b.length) && diff.length < 3; i++) if (a[i] !== b[i]) diff.push(`   site: ${a[i]}\n   app : ${b[i]}`);
    await site.screenshot({ path: path.join(OUT, `${name}-site.png`) }); await win.screenshot({ path: path.join(OUT, `${name}-app.png`) });
    ok(!diff.length && a.length > 5, `${name}: same as the website (${a.length} elements)`);
    if (diff.length) console.log(diff.join('\n'));
  };
  const answerAll = async (p, option) => p.evaluate((o) => { document.querySelectorAll('[id^=lbl_]').forEach((l) => { if (l.id.endsWith(`_${o}`)) l.click(); }); }, option);
  const solve = async (p, url, option) => { await p.goto(ORIGIN + url); await settle(p); await answerAll(p, option); await p.click('.js-submit-btn:visible'); await p.waitForSelector('#resultModal:not(.hidden)'); };

  /** The Library: every name; an own test opens the four ways to solve, another one says it is not chosen. */
  const checkLibrary = async (when) => {
    await win.goto(`${ORIGIN}/library`); await settle(win); await win.evaluate(() => { libSetTonnage(TESTS[0].tonnage); showDept('deck'); });
    await win.evaluate(() => { [...document.querySelectorAll('#deckRanks .rank-card')].filter((c) => c.querySelector('.tcard')).slice(0, 1).forEach((c) => tog(c.id.slice(2))); }); await pause(700);
    const card = (id) => `#deckRanks .rank-card.open #tc${id}`;
    ok(await win.isVisible(card(T)) && await win.isVisible(card(info.other_id)), `${when}: the Library has the names of all tests`);
    await win.click(`${card(info.other_id)} .lib-btn`); await pause(300); await win.screenshot({ path: path.join(OUT, `program-library-popup-${when}.png`) });
    ok(/не фигурира|not among/.test(await win.textContent('#notChosenModal .auth-panel')) && await win.isVisible('#notChosenModal') && !(await win.$('#notChosenModal i, #notChosenModal svg, #notChosenModal img')), `${when}: a test that is not chosen says so, without icons`);
    await win.click('#notChosenModal .auth-submit-btn'); await win.click(`${card(T)} .lib-btn`); await pause(300); await win.screenshot({ path: path.join(OUT, `program-library-${when}.png`) });
    ok(await win.evaluate(() => [...document.querySelectorAll('body > .demo-ddm a')].map((a) => a.getAttribute('href')).join()) === ['', '?shuffle=true', when === 'online' ? '/all-mistakes' : '/mistakes', '/simulator'].map((x) => `/test/${T}${x}`).join(), `${when}: a chosen test opens the four ways to solve`);
    ok(await win.evaluate(() => document.querySelector('body > .demo-ddm').offsetWidth) === 288, `${when}: the menu is as wide as its text`);
    await win.click('body > .demo-ddm a >> nth=1'); await win.waitForURL(/shuffle=true/); await settle(win); ok(await win.evaluate(() => window.TEST_DATA.testType) === 'mix', `${when}: and Mix starts from there`);
  };
  const checkIcon = async (when) => {
    await win.goto(`${ORIGIN}/dashboard`); await settle(win); await win.mouse.move(640, 1); await win.hover('#userMenuBtn'); await pause(1300);
    ok((await win.textContent('.tip')) === 'e2e@test.bg', `${when}: the icon shows the e-mail of the account`); await win.screenshot({ path: path.join(OUT, `program-icon-${when}.png`) });
    await win.click('#userMenuBtn'); await pause(300); ok(!(await win.isVisible('#userMenuPopup')) && !(await win.isVisible('#settingsModal')), `${when}: a click opens nothing`);
    ok(await win.evaluate(() => { const i = document.querySelector('#userMenuBtn img.avatar-img'); return !!i && i.naturalWidth > 0; }), `${when}: the photo of the account is there`);
    await win.mouse.move(640, 1); await pause(200);
  };
  /** Forgets the tests that the steps before left unfinished. */
  const forget = async () => { await win.goto(`${ORIGIN}/dashboard`); await settle(win); await win.evaluate(async () => { for (const p of await (await fetch('/test-progress')).json()) await fetch(`/test-progress?test=${p.test_id}&type=${p.type}`, { method: 'DELETE' }); }); };
  const PAGES = [
    ['/dashboard', 'dashboard'], ['/library', 'library'], ['/all-mistakes', 'all-mistakes'], ['/history', 'history'],
    [`/test/${T}`, 'test'],
    [`/test/${T}`, 'test-settings', async (p) => { await p.evaluate(() => (document.getElementById('prefsBtn').offsetParent ? document.getElementById('prefsBtn') : document.getElementById('simMenuBtn')).click()); await p.evaluate(() => { document.querySelector('.pm-exit').href = '/dashboard'; }); }],
  ];
  const size = async (w, h) => { await site.setViewportSize({ width: w, height: h }); await app.evaluate(({ BrowserWindow }, x) => { BrowserWindow.getAllWindows()[0].setContentSize(x[0], x[1]); }, [w, h]); await pause(300); };
  // a new account: Mistakes is dimmed in the Library and on Home, and says how many runs are missing
  const openMenu = async () => { await win.goto(`${ORIGIN}/library`); await settle(win); await win.evaluate(() => { libSetTonnage(TESTS[0].tonnage); showDept('deck'); tog([...document.querySelectorAll('#deckRanks .rank-card')].find((c) => c.querySelector('.tcard')).id.slice(2)); }); await pause(700); await win.click(`#deckRanks .rank-card.open #tc${T} .lib-btn`); await pause(300); };
  await openMenu(); await win.screenshot({ path: path.join(OUT, 'program-library-new.png') });
  ok(/Реши още 2 теста/.test(await win.textContent('body > .demo-ddm .dml--off')) && await win.evaluate(() => document.querySelectorAll('body > .demo-ddm a').length) === 3, 'no runs yet: Mistakes is dimmed and says what is missing');
  await win.click('body > .demo-ddm .dml--off'); await pause(300); ok(win.url().endsWith('/library') && await win.isVisible('body > .demo-ddm'), 'a click on it does nothing');
  // two runs first, so History, Mistakes and the numbers have something to show
  await solve(win, `/test/${T}`, 1); await win.click('#viewMistakesBtn'); await win.waitForURL(/\/result\/\d+$/); ok(true, 'Test solved online; View mistakes opens the review of the website');
  const firstResult = win.url();
  await solve(win, `/test/${T}?shuffle=true`, 0);
  await pause(3500);
  for (const [url, name, act] of PAGES) if (!['all-mistakes', 'library', 'dashboard', 'history'].includes(name)) await both(url, `online-${name}`, act);
  await win.goto(`${ORIGIN}/all-mistakes`); await settle(win); await win.screenshot({ path: path.join(OUT, 'program-all-mistakes.png') });
  ok(!(await win.$('#amNotActiveModal, .am-offer-btn')), 'All Mistakes is in every paid plan: no window, nothing is offered for money');
  for (const p of [site, win]) { await p.goto(`${ORIGIN}/history`); await settle(p); }          // the arrow of the review leads to the last page: the same one in both
  await both(firstResult.slice(ORIGIN.length), 'online-review');
  for (const [w, h] of [[390, 844], [768, 1000], [1580, 960]]) {
    await size(w, h);
    for (const i of [4, 5]) await both(PAGES[i][0], `online-${w}-${PAGES[i][1]}`, PAGES[i][2]);
    for (const n of ['dashboard', 'history', 'library']) { await win.goto(`${ORIGIN}/${n}`); await settle(win); await win.screenshot({ path: path.join(OUT, `program-${n}-${w}.png`) }); ok(await win.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), `${n} at ${w}px: nothing sticks out`); }
  }
  await size(W, H);
  // the simulator picks random questions: compare the page without them
  for (const p of [site, win]) { await p.goto(`${ORIGIN}/test/${T}/simulator`); await settle(p); }
  await win.screenshot({ path: path.join(OUT, 'online-simulator-app.png') }); await site.screenshot({ path: path.join(OUT, 'online-simulator-site.png') });
  ok(await win.evaluate(() => document.getElementById('simContent').dataset.admin) === 'BG', 'simulator of a BG test has the BG style');

  // the icon of the side menu: no menu, only the e-mail (and the photo of the account)
  const photo = await win.screenshot({ clip: { x: 0, y: 0, width: 64, height: 64 } });
  const up = await bctx.request.post(`${ORIGIN}/settings/avatar`, { multipart: { avatar: { name: 'a.png', mimeType: 'image/png', buffer: photo } }, headers: { 'X-Requested-With': 'XMLHttpRequest' } }); ok(up.ok(), 'a photo is added on the website');
  await checkIcon('online');
  ok(await win.evaluate(() => ![...document.querySelectorAll('.not-in-program')].some((n) => n.offsetParent)) && await win.evaluate(() => !document.querySelector('form[action*="checkout"], #plansModal')), 'no payments, support or account in the program');
  await checkLibrary('online');
  await win.goto(`${ORIGIN}/test/${T}`); await settle(win); await win.hover('.test-hdr-type'); await pause(600);
  ok(!(await win.$('.tip')), 'the name of the test does not jump out at once'); await pause(700);
  ok(await win.evaluate(() => { const c = getComputedStyle(document.querySelector('.tip')); return `${c.backgroundColor} ${c.color}`; }) === 'rgb(255, 255, 255) rgb(10, 10, 10)', 'the label has the light background of the test');
  ok((await win.textContent('.tip')) === 'Deck E2E', 'the pointer on TEST shows the name of the test'); await win.screenshot({ path: path.join(OUT, 'program-tip.png') });
  await win.mouse.move(640, 400); await pause(200); ok(!(await win.$('.tip')), 'and it goes away');
  await win.goto(`${ORIGIN}/test/${T}/simulator`); await settle(win); await win.hover('.sim-hdr-timer'); await pause(1300); ok((await win.textContent('.tip')) === 'Deck E2E', 'the same in the simulator');
  await win.goto(`${ORIGIN}/billing/plans`); await settle(win);
  ok(win.url() === `${ORIGIN}/dashboard`, 'an address of the payments leads back to Home');
  // a change of the website while the program is open: with the button at once, and by itself at the next check
  const css = path.join(ROOT, '..', 'app/static/css/program.css'), before0 = fs.readFileSync(css);
  try {
    fs.appendFileSync(css, '\n:root { --e2e: 1; }\n'); await win.click('.program-refresh:visible'); await pause(2500);
    ok(await win.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--e2e').trim()) === '1', 'the refresh button brings the change of the website');
    fs.appendFileSync(css, '\n:root { --e2e: 2; }\n'); await pause(1500);
    await app.evaluate(({ app: a, BrowserWindow }) => a.emit('browser-window-focus', {}, BrowserWindow.getAllWindows()[0])); await pause(6000);
    ok(await win.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--e2e').trim()) === '2', 'the change comes by itself when the window is used again');
  } finally { fs.writeFileSync(css, before0); }
  await pause(500);
  // pictures
  await win.goto(`${ORIGIN}/test/${T}`); await settle(win);
  await win.click('#qbox_0 img.q-image'); await pause(400);
  ok(await win.evaluate(() => document.getElementById('imgModal').classList.contains('open')), 'click on a picture opens it');
  await win.keyboard.press('Escape');
  // the colour of the answer with the pointer still over it
  await win.evaluate(() => { window._testPrefs = { ...window._testPrefs, reveal_answers: true }; });
  const colour = (id) => win.evaluate((x) => getComputedStyle(document.getElementById(x)).backgroundColor, id);
  await win.click('#lbl_2_0'); await pause(350); const over = await colour('lbl_2_0'); await win.screenshot({ path: path.join(OUT, 'program-answer.png') }); await win.click('#lbl_3_1'); await pause(350); const wrong = await colour('lbl_3_1'); await win.mouse.move(640, 1); await pause(350);
  ok(/^rgba\(16, 185, 129/.test(over) && over === await colour('lbl_2_0') && /^rgba\(244, 63, 94/.test(wrong), 'the colour of the answer shows at once, also under the pointer');
  await forget();

  // reading settings are saved in the account
  await win.evaluate(() => fetch('/api/test-preferences', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ theme: 'light', q_font_size: 8 }) }));
  ok((await (await bctx.request.get(`${ORIGIN}/api/test-preferences`)).json()).q_font_size === 8, 'reading settings changed in the program are changed on the website');
  // a login in a browser does not throw the program out, and the other way round
  await site.goto(`${ORIGIN}/dashboard`); ok(site.url() === `${ORIGIN}/dashboard`, 'the browser stays signed in next to the program');
  // language, F5, a new window, addresses of other sites, log out that is cancelled
  const setLang = (l) => win.evaluate(async (x) => { const f = new FormData(); f.append('lang', x); const r = await fetch('/set-language', { method: 'POST', body: f }); return r.status; }, l);
  await win.goto(`${ORIGIN}/history`); ok(await setLang('en') === 200, 'language change is accepted'); await settle(win);
  await app.evaluate(({ BrowserWindow }) => { BrowserWindow.getAllWindows()[0].webContents.emit('before-input-event', { preventDefault() {} }, { type: 'keyDown', key: 'F5' }); }); await pause(2500);
  ok(await win.evaluate(() => /\b(passed|failed)\b/i.test(document.body.innerText) && !/издържан/i.test(document.body.innerText)), 'F5 reloads the page, now in English');
  await setLang('bg');
  await app.evaluate(({ shell, dialog }) => { global.opened = []; shell.openExternal = async (u) => { global.opened.push(u); }; dialog.showMessageBox = async (_w, o) => { global.asked = o.message; return { response: 1 }; }; });
  await win.evaluate(() => { window.open('https://example.com/x', '_blank'); });
  await win.evaluate(() => { const a = document.createElement('a'); a.href = 'https://example.com/y'; document.body.appendChild(a); a.click(); }); await pause(600);
  ok(JSON.stringify(await app.evaluate(() => global.opened)) === '["https://example.com/x","https://example.com/y"]' && win.url().startsWith(ORIGIN), 'addresses of other sites open in the browser of the user');
  const second = app.waitForEvent('window'); await win.evaluate(() => { window.open('/history', '_blank'); }); const w2 = await second; await settle(w2);
  ok(w2.url() === `${ORIGIN}/history`, 'a second window of the program is signed in too'); await w2.close();
  await win.evaluate(() => { window.location.href = '/logout'; }); await pause(1200);
  ok(/Да изляза/.test(await app.evaluate(() => global.asked)) && win.url().startsWith(ORIGIN), 'Log out asks first; Cancel leaves everything');
  await win.goto(`${ORIGIN}/dashboard`); await pause(6000);

  // ---- no server ----------------------------------------------------------------------------------------------
  const online = {};
  for (const [url, name, act] of PAGES) { await win.goto(ORIGIN + url); await settle(win); if (act) { await act(win); await win.waitForTimeout(600); } online[name] = await win.evaluate(describe); }
  online.review = (await win.goto(firstResult), await settle(win), await win.evaluate(describe));
  await stop(srv);
  const same = async (url, name, act) => {
    await win.goto(url.startsWith('http') ? url : ORIGIN + url); await settle(win); if (act) { await act(win); await win.waitForTimeout(600); }
    const b = await win.evaluate(describe), a = online[name];
    const norm = (x) => (x || '').replace(/\/qimage\/[^ ]+/g, 'IMG');
    const diff = []; for (let i = 0; i < Math.max(a.length, b.length) && diff.length < 3; i++) if (norm(a[i]) !== norm(b[i])) diff.push(`   online : ${a[i]}\n   offline: ${b[i]}`);
    await win.screenshot({ path: path.join(OUT, `offline-${name}-app.png`) });
    ok(!diff.length, `offline-${name}: same page without internet (${b.length} elements)`);
    if (diff.length) console.log(diff.join('\n'));
  };
  for (const [url, name, act] of PAGES) await same(url, name, act);
  await same(firstResult, 'review');
  ok(await win.evaluate(() => { const i = document.querySelector('#qbox_0 img'); return i.complete && i.naturalWidth > 0; }), 'pictures of the questions are there without internet');

  await win.goto(`${ORIGIN}/dashboard`); await settle(win); ok(await lighthouse(win), 'the lighthouse is there without internet too');
  const speak = (l) => win.evaluate(async (x) => { const f = new FormData(); f.append('lang', x); return (await fetch('/set-language', { method: 'POST', body: f })).status; }, l);
  await speak('en'); await win.goto(`${ORIGIN}/history`); await settle(win);
  ok(await win.evaluate(() => /\b(passed|failed)\b/i.test(document.body.innerText) && !/издържан/i.test(document.body.innerText)), 'the language can be changed without internet'); await speak('bg'); await win.goto(`${ORIGIN}/dashboard`); await settle(win);
  const left = () => win.evaluate(() => document.querySelector('.dash-tests-count').textContent.trim());
  await win.goto(`${ORIGIN}/dashboard`); await settle(win); const before = await left();
  await solve(win, `/test/${T}?shuffle=true`, 1); await win.click('#viewMistakesBtn'); await win.waitForURL(/\/result\/9\d{12}$/); await settle(win);
  ok(await win.evaluate(() => document.querySelectorAll('.is-wrong').length) === 4, 'solved without internet; the review shows the mistakes');
  await win.goto(`${ORIGIN}/test/${T}/mistakes`); await settle(win);
  ok(await win.evaluate(() => window.TEST_DATA.testType === 'mistakes' && window.TEST_DATA.totalQuestions === 4), 'Mistakes works without internet');
  await win.goto(`${ORIGIN}/test/${T}/simulator`); await settle(win);
  await win.keyboard.press('KeyA'); await pause(200);
  await win.evaluate(() => { for (let i = 0; i < 4; i++) { const o = document.querySelector('#answersContainer label, #answersContainer button, #answersContainer > *'); if (o) o.click(); window.nextQuestion(); } });
  await win.screenshot({ path: path.join(OUT, 'offline-simulator-app.png') });
  ok(await win.evaluate(() => document.getElementById('simContent').dataset.admin === 'BG' && document.getElementById('timerDisplay').textContent.length >= 5), 'simulator works without internet');
  await forget();
  await win.evaluate(() => fetch('/api/test-preferences', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ q_font_size: 3 }) }));
  await win.goto(`${ORIGIN}/dashboard`); await settle(win); const after = await left();
  ok(parseInt(after, 10) === parseInt(before, 10) - 1, `the attempt is counted at once (${before} -> ${after})`);
  ok((await win.textContent('#historyList .dash-hist-row')).includes('0/4'), 'the result is in the history at once');
  await win.goto(`${ORIGIN}/history`); await settle(win);
  ok(await win.evaluate(() => document.querySelectorAll('#historyList .dash-hist-row').length) === 3 && !(await win.$('.history-page .fa-eye')), 'History page has it too, as the rows of Home, without the eye');
  await win.click('#historyList .dash-hist-row .dash-hist-pct'); await win.waitForURL(/\/result\/9\d{12}$/); ok(true, 'a click on the row opens the review'); await win.goto(`${ORIGIN}/history`); await settle(win);
  await win.goto(`${ORIGIN}/dashboard`); await settle(win); ok(await win.evaluate(() => document.querySelectorAll('#historyList .dash-hist-row').length) === 1, 'Home shows only the last result'); await win.goto(`${ORIGIN}/history`); await settle(win);
  await win.screenshot({ path: path.join(OUT, 'offline-history3-app.png') });
  const scaleIs = () => win.evaluate(() => {          // the scale against the rows of History: Test, Mix and Simulator only; the last five on Home
    const rows = [...document.querySelectorAll('#historyList .dash-hist-row')].map((e) => ({ kind: e.querySelector('.dash-hist-kind').className, pct: parseFloat(e.querySelector('.dash-hist-pct').textContent) }));
    const all = rows.filter((x) => /--(test|mix|simulator)/.test(x.kind)).map((x) => x.pct), avg = (a) => a.reduce((x, y) => x + y, 0) / a.length;
    return { five: avg(all.slice(0, 5)) };
  });
  const want = await scaleIs(); ok(!(await win.$('.history-stats, .pass-scale-track')), 'History is only the list of results');
  await win.goto(`${ORIGIN}/dashboard`); await settle(win); const ready = await win.evaluate(() => [...document.querySelectorAll('.dash-ready')].map((e) => [e.className.replace('dash-ready', '').trim(), e.querySelector('b').textContent.trim()]));
  ok(ready.some(([level, x]) => Math.abs(parseInt(x, 10) - want.five) <= 0.51 && level === (parseInt(x, 10) >= 90 ? 'is-ok' : parseInt(x, 10) < 70 ? 'is-low' : 'is-mid')) && !(await win.$('.dash-stats')), `Home: the scale of the test has its last runs ${JSON.stringify(ready)}`);
  await win.goto(`${ORIGIN}/history`); await settle(win);
  await checkLibrary('offline'); await checkIcon('offline');
  await win.goto(`${ORIGIN}/activate/department`).catch(() => {}); await settle(win);
  ok((await win.textContent('#flash-container')).includes('Няма връзка'), 'a page that needs the server says so with the message card of the website');
  await win.screenshot({ path: path.join(OUT, 'offline-message-app.png') });

  // ---- the server is back ----------------------------------------------------------------------------------------
  srv = await serve(db, 'keep');
  await pause(8500);
  await win.goto(`${ORIGIN}/dashboard`); await app.evaluate(({ app: a, BrowserWindow }) => a.emit('browser-window-focus', {}, BrowserWindow.getAllWindows()[0]));
  await pause(6000);
  await site.goto(`${ORIGIN}/history`); await settle(site);
  ok(await site.evaluate(() => document.querySelectorAll('.dash-hist-row').length) === 3, 'back online: the result is on the website, once');
  ok((await (await bctx.request.get(`${ORIGIN}/api/test-preferences`)).json()).q_font_size === 3, 'back online: the reading settings are on the website');

  // test in progress when the connection drops
  await forget(); await win.goto(`${ORIGIN}/test/${T}`); await settle(win); await answerAll(win, 0); await stop(srv);
  await win.click('.js-submit-btn:visible'); await win.waitForSelector('#resultModal:not(.hidden)', { timeout: 20000 });
  ok((await win.textContent('#resultScore')) === '100%', 'connection lost in the middle of a test: the result is not lost');

  // a server that gives the program no session: the kept pages, no circle of redirects
  fs.writeFileSync(`${db}.old`, ''); srv = await serve(db, 'keep'); await pause(8500);
  await app.evaluate(({ session }, o) => session.defaultSession.cookies.remove(o, 'session'), ORIGIN);
  await win.goto(`${ORIGIN}/dashboard`); await settle(win);
  ok(await win.evaluate(() => !!document.querySelector('.dash-tests-count')), 'no session from the server: the kept pages are shown');
  fs.unlinkSync(`${db}.old`);

  // the next start of a linked computer: straight to the website
  await app.close();
  app = await launch(ud, 'a'); win = await app.firstWindow(); win.on('pageerror', (e) => errors.push(`${win.url()} ${e.message}`));
  const seen = []; win.on('framenavigated', (f) => seen.push(f.url()));
  await win.waitForSelector('.dash-tests-count', { timeout: 30000 });
  ok(!seen.some((u) => u.startsWith('file:')), 'started again: straight to Home, no lighthouse screen');
  await pause(5000);

  // a new version of the program itself: the refresh button brings it, no installer
  const eng = path.join(dir, 'engine'); process.env.E2E_ENGINE_ROOT = eng;
  const publish = (v, main) => { fs.rmSync(eng, { recursive: true, force: true }); for (const f of ['main.js', 'preload.js', 'src', 'renderer']) fs.cpSync(path.join(ROOT, f), path.join(eng, f), { recursive: true }); fs.writeFileSync(path.join(eng, 'src/version.json'), JSON.stringify({ version: v })); if (main) fs.writeFileSync(path.join(eng, 'main.js'), main); };
  publish('0.99.1'); await stop(srv); srv = await serve(db, 'keep'); await pause(9000);
  const refreshButton = async () => {
    await app.evaluate(({ app: a }) => { a.relaunch = (o) => { process.getBuiltinModule('node:fs').writeFileSync(`${a.getPath('userData')}/relaunch.json`, JSON.stringify(o)); }; });
    const closed = app.waitForEvent('close', { timeout: 40000 }); await win.click('.program-refresh:visible').catch(() => {}); await closed;
    return JSON.parse(fs.readFileSync(path.join(ud, 'relaunch.json'), 'utf8')).args;
  };
  const again = async () => { app = await launch(ud, 'a'); win = await app.firstWindow(); win.on('pageerror', (e) => errors.push(`${win.url()} ${e.message}`)); await win.waitForSelector('.dash-tests-count, .history-row', { timeout: 30000 }); };
  const running = () => app.evaluate(() => { const e = global.maradtestHost.engine; return e.running; });
  await win.goto(`${ORIGIN}/history`); await settle(win);
  const oldId = await running();
  const args = await refreshButton(); ok(args.includes('--page=/history'), 'a new version of the program: the refresh button starts it again on the same page');
  await again(); const newId = await running(); await pause(1000);
  ok(await app.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows()[0].getTitle()) === 'MARADTEST v0.99.1', 'the title of the window says the version');
  ok(newId !== oldId && fs.existsSync(path.join(ud, 'engine', newId, 'main.js')) && !fs.existsSync(path.join(ud, 'engine', 'trying.json')), 'the new version runs, without an installer');
  await win.goto(`${ORIGIN}/test/${T}`); await settle(win); publish('0.99.2', "throw new Error('broken version');");
  await app.evaluate(({ app: a, BrowserWindow }) => a.emit('browser-window-focus', {}, BrowserWindow.getAllWindows()[0])); await pause(6000);
  ok(win.url().includes('/test/'), 'during a test nothing is restarted');
  await app.close();
  const broken = spawn(path.join(ROOT, 'node_modules/electron/dist/electron'), ['--no-sandbox', '--password-store=basic', `--user-data-dir=${ud}`, ROOT], { env: { ...env, MARADTEST_TEST_MACHINE: 'a'.repeat(64) }, stdio: 'ignore', detached: true });
  await new Promise((r) => { broken.on('exit', r); }); await pause(4000);
  for (const p of fs.readdirSync('/proc')) if (/^\d+$/.test(p)) { try { if (fs.readFileSync(`/proc/${p}/cmdline`, 'utf8').includes(`--user-data-dir=${ud}`)) process.kill(Number(p), 'SIGKILL'); } catch (e) { /* gone */ } }
  await pause(1000); for (const f of ['SingletonLock', 'SingletonSocket', 'SingletonCookie']) fs.rmSync(path.join(ud, f), { force: true });
  await again(); ok(await running() === oldId, 'a version that cannot start is left out: the installed one opens');
  await pause(5000);

  // a test that was not finished: closed by a crash, goes on after the next start - online and without internet
  const kill = async () => { const pid = app.process().pid; process.kill(pid, 'SIGKILL'); await pause(1500); for (const f of ['SingletonLock', 'SingletonSocket', 'SingletonCookie']) fs.rmSync(path.join(ud, f), { force: true }); };
  await forget();
  const given = () => win.evaluate(() => JSON.stringify(answers));
  await win.goto(`${ORIGIN}/test/${T}?shuffle=true`); await settle(win);
  const order = await win.evaluate(() => allQuestions.map((q) => q.id));
  await win.click(`#lbl_${order[0]}_0`); await pause(200); await win.click(`#lbl_${order[1]}_1`); await pause(400); const was = await given();
  await kill(); await again(); await win.waitForSelector('#unfinishedTests:not([hidden])'); await win.waitForTimeout(400); await win.screenshot({ path: path.join(OUT, 'program-unfinished-home.png') });
  ok(/2\/4/.test(await win.textContent('#unfinishedList')) && /МИКС|Микс/.test(await win.textContent('#unfinishedList')), 'closed by a crash: Home shows the unfinished test');
  await win.click('#unfinishedList .dash-hist-row'); await win.waitForURL(/resume=1/); await settle(win);
  ok(JSON.stringify(await win.evaluate(() => allQuestions.map((q) => q.id))) === JSON.stringify(order) && await given() === was && await win.evaluate(() => document.querySelectorAll('#questionsContainer input:checked').length) === 2 && (await win.textContent('#answeredCount')).trim() === '2 / 4', 'it goes on with the same questions, order and answers');
  await win.screenshot({ path: path.join(OUT, 'program-resumed.png') });
  // the same list in the account: started here it goes on on the website, and the other way round
  const inAccount = async () => (await (await bctx.request.get(`${ORIGIN}/test-progress`)).json()).map((p) => [p.type, Object.keys(p.answers).length].join()).sort().join(' ');
  await pause(2500); ok(await inAccount() === 'mix,2', `what was started in the program is in the account: ${await inAccount()}`);
  const onSite = (given) => bctx.request.post(`${ORIGIN}/test-progress?test=${T}&type=mix`, { data: { question_ids: order, answers: given, at: 1, seconds: 50, shuffled: true } });
  const twoAnswers = JSON.parse(was); await onSite({ ...twoAnswers, [order[2]]: 0 });
  await win.goto(`${ORIGIN}/dashboard`); await win.waitForSelector('#unfinishedTests:not([hidden])'); ok(/3\/4/.test(await win.textContent('#unfinishedList')), 'went on on the website: the program has the new answer too');
  await win.click('#unfinishedList .dash-hist-row'); await win.waitForURL(/resume=1/); await settle(win); ok(Object.keys(JSON.parse(await given())).length === 3, 'and goes on from there');
  await win.goto(`${ORIGIN}/dashboard`); await settle(win); await pause(2500); await onSite(twoAnswers); await win.goto(`${ORIGIN}/dashboard`); await settle(win);
  await stop(srv); await pause(500);
  await win.goto(`${ORIGIN}/test/${T}?shuffle=true`); await settle(win); await win.waitForSelector('#resumeModal', { state: 'visible' }); await win.screenshot({ path: path.join(OUT, 'program-resume-popup.png') });
  ok(/2 от 4/.test(await win.textContent('#resumeCount')), 'without internet: opened again, it asks whether to go on');
  await win.click('#resumeModal .auth-submit-btn'); await win.waitForURL(/resume=1/); await settle(win); ok(await given() === was, 'and goes on');
  srv = await serve(db, 'keep'); await pause(9000);
  await win.evaluate(() => { window._testPrefs = { ...window._testPrefs, test_layout: 'single' }; applyLayout(); });          // Check: pale until everything is answered
  const check = () => win.evaluate(() => ({ ready: document.getElementById('singleFinish').classList.contains('is-ready'), back: getComputedStyle(document.getElementById('singleFinish')).backgroundColor, at: singleIdx }));
  let chk = await check(); ok(!chk.ready && /0\.06\)$/.test(chk.back), 'Check is pale while questions are left ' + JSON.stringify(chk));
  await win.click('#singleFinish'); await pause(300); ok((await check()).at === 2 && !(await win.isVisible('#resultModal')), 'and leads to the first one without an answer');
  await win.click(`#lbl_${order[2]}_0`); await win.click('#singleNext'); await win.click(`#lbl_${order[3]}_0`); await pause(500); chk = await check(); ok(chk.ready && /0\.34\)$/.test(chk.back), 'all answered: it is green');
  await win.evaluate(() => { window._testPrefs = { ...window._testPrefs, test_layout: 'list' }; applyLayout(); }); await pause(300); await win.click('.js-submit-btn:visible'); await win.waitForSelector('#resultModal:not(.hidden)');
  await win.goto(`${ORIGIN}/dashboard`); await settle(win); ok(!(await win.isVisible('#unfinishedTests')), 'finished: it is not in the list any more');
  await win.goto(`${ORIGIN}/test/${T}/simulator`); await settle(win); const simOrder = await win.evaluate(() => questions.map((q) => q.id)); const simLook = () => win.evaluate(() => [document.getElementById('simContent').dataset.admin, [...document.querySelectorAll('#simContent header *, .sim-menu *')].map((e) => { const r = e.getBoundingClientRect(); return `${e.tagName}.${e.id}.${Math.round(r.y)}.${Math.round(r.height)}`; }).join()].join()); await win.click('#answersContainer button'); await pause(400); const look = await simLook(); await win.click('#answersContainer button'); await pause(300);
  await win.evaluate(() => { secondsLeft = 1234; }); await pause(11000); await win.goto(`${ORIGIN}/test/${T}/simulator`); await settle(win); await win.waitForSelector('#resumeModal', { state: 'visible' });
  await win.click('#resumeModal .auth-submit-btn'); await win.waitForURL(/resume=1/); await settle(win);
  ok(JSON.stringify(await win.evaluate(() => questions.map((q) => q.id))) === JSON.stringify(simOrder) && await win.evaluate(() => Object.keys(answers).length === 1 && secondsLeft < 1235 && secondsLeft > 1200), 'the simulator goes on with its questions and the time that was left');
  await win.click('#answersContainer button'); await pause(400); ok(look.startsWith('BG,') && look.length > 200 && await simLook() === look, 'and looks the same as when it was opened for the first time');
  await win.goto(`${ORIGIN}/test/${T}/simulator`); await settle(win); await win.waitForSelector('#resumeModal', { state: 'visible' }); await win.click('#resumeModal .dn-secondary-btn'); await pause(2500);
  ok(!(await win.isVisible('#resumeModal')) && await given() === '{}' && await win.evaluate(() => secondsLeft > 3500), 'Start again: a new simulator with the whole time');
  // a skipped question stays without an answer; when all are answered there is no popup, only the button between the arrows
  const simState = () => win.evaluate(() => ({ n: Object.keys(answers).length, at: currentIdx, free: questions.map((q, i) => (answers[q.id] === undefined ? i : -1)).filter((i) => i >= 0).join(), popup: !!document.querySelector('.auth-overlay[style*="block"]'), button: document.getElementById('btnFinishReview').getClientRects().length > 0, counter: document.getElementById('questionCounter').textContent.trim() }));
  for (let i = 0; i < 4; i++) { if (i !== 1) await win.click('#answersContainer button'); if (i < 3) await win.click('#btnNext'); }
  let sim = await simState(); ok(sim.n === 3 && sim.free === '1' && !sim.popup && !sim.button && /^3 \/ 4/.test(sim.counter), 'simulator: the skipped question is not counted at the last one ' + JSON.stringify(sim));
  await win.click('#btnNext', { clickCount: 2 }); sim = await simState(); ok(sim.at === 1 && sim.free === '1' && !sim.popup && !sim.button, 'the arrow goes back to it and gives no answer by itself');
  await win.click('#answersContainer button'); await pause(300); sim = await simState(); ok(sim.n === 4 && !sim.popup && sim.button, 'all answered: no popup, only the button between the arrows ' + JSON.stringify(sim));
  await win.screenshot({ path: path.join(OUT, 'program-sim-finish.png') });
  await win.click('#btnFinishReview'); await win.waitForSelector('#resultModal:not(.hidden)', { timeout: 15000 }); ok(true, 'the button ends the simulator');

  // All Mistakes: which questions are asked is chosen inside the test, and the test goes on at once
  await (await fetch(`${ORIGIN}/_e2e/plus`)).text(); await solve(win, `/test/${T}`, 1); await solve(win, `/test/${T}?shuffle=true`, 1); await pause(4000); await win.goto(`${ORIGIN}/all-mistakes`); await settle(win);
  ok(await win.evaluate(() => document.querySelectorAll('.am-main .dash-action-btn').length === 2 && !document.querySelector('.am-main a[href*="/review"]')), 'All Mistakes: Load and Mistakes, nothing else');
  await win.screenshot({ path: path.join(OUT, 'program-am.png') });
  const amState = () => win.evaluate(() => ({ ids: allQuestions.map((q) => q.id).join(), answers: JSON.stringify(answers), type: TEST_DATA.testType, count: document.getElementById('answeredCount').textContent, total: document.getElementById('amTotal').getClientRects().length ? document.getElementById('amTotal').textContent : '', switches: [...document.querySelectorAll('.js-choose')].map((b) => (b.disabled ? 'x' : b.getAttribute('aria-pressed') === 'true' ? 0 : 1)).join('') }));
  const flip = async (id) => { await win.click(`.js-choose[data-id="${id}"]`); await pause(500); };
  for (const when of ['online', 'offline']) {
    if (when === 'offline') { await stop(srv); await pause(500); }
    await win.goto(`${ORIGIN}/dashboard`); await settle(win); if (when === 'offline') { ok(/ВСИЧКИ ГРЕШКИ/i.test(await win.textContent('#unfinishedList')), 'Home shows an unfinished run of All Mistakes'); ok(await win.evaluate(() => { const r = document.querySelector('.unf-row'), v = (s) => r.querySelector(s).getClientRects().length > 0; return v('.dash-resume') && v('.unf-date') && !v('.unf-line') && getComputedStyle(r.querySelector('.unf-count')).fontWeight === '400' && !/ Level/.test(document.querySelector('main').innerText); }), 'without internet: the cards with less text'); await win.hover('#tests .dash-tests-count'); await win.waitForSelector('.tip'); ok(/^Решени \d+ от \d+ теста, остават \d+$/.test(await win.textContent('.tip')), 'and the label of the tests left'); await win.mouse.move(640, 1); await win.screenshot({ path: path.join(OUT, 'program-home-offline.png') }); await win.screenshot({ path: path.join(OUT, 'program-am-unfinished.png') }); }
    await forget(); await win.click('a[href="/all-mistakes"]:visible'); await settle(win); await win.click('.am-main .dash-action-btn.blue'); await win.waitForURL(/test\/\d+\/all-mistakes$/); await settle(win);
    ok(await win.evaluate(() => [...document.querySelectorAll('[data-back]')].length === 4 && [...document.querySelectorAll('[data-back]')].every((x) => x.getAttribute('href') === '/all-mistakes')), `${when}: leaving the test goes back to All Mistakes`);
    let s = await amState(); ok(s.ids === '1,2,3,4' && s.switches === '' && s.count === '0 / 4' && s.total === '#4', `${when}: All Mistakes opens without switches ${JSON.stringify(s)}`);
    const order = async (v) => { await win.evaluate((x) => setPref('mistakes_order', x), v); await pause(500); };
    await win.hover('#amTotal'); await win.waitForSelector('.tip'); ok(/^Всички грешки · ./.test(await win.textContent('.tip')) && !(await win.$('.test-hdr-type')), `${when}: the header has only the number, its label says what it is`); await win.mouse.move(5, 500);
    await win.click('#simMenuBtn'); await pause(200); ok(await win.isVisible('[data-pref-switch="mistakes_order"]'), `${when}: the order is chosen in the settings of the test`); await win.screenshot({ path: path.join(OUT, `program-am-order-${when}.png`) });
    await win.click('[data-pref-switch="mistakes_order"]'); await pause(500); s = await amState(); ok(s.ids !== '1,2,3,4' && s.ids.split(',').sort().join() === '1,2,3,4', `${when}: shuffled at once ${s.ids}`);
    await win.reload(); await settle(win); await pause(300); ok((await amState()).ids !== '1,2,3,4', `${when}: the choice is remembered`);
    await order('order'); s = await amState(); ok(s.ids === '1,2,3,4', `${when}: by number again ${s.ids}`);
    await win.click('#lbl_2_1'); await win.click('#lbl_3_0'); await win.click('.am-showall'); await pause(400); await flip(3); s = await amState();
    ok(s.switches === '1101' && s.answers === '{"2":1}' && s.count === '1 / 3' && s.total === '#4', `${when}: the tick shows a switch on every question; one is switched off ${JSON.stringify(s)}`);
    await win.screenshot({ path: path.join(OUT, `program-am-choose-${when}.png`) });
    await win.click('.am-showall'); await pause(400); s = await amState(); ok(s.ids === '1,2,4' && s.switches === '' && s.total === '#4' && s.answers === '{"2":1}' && await win.evaluate(() => document.querySelector('#lbl_2_1 input').checked), `${when}: without the tick it is gone, the answer of the other one is kept`);
    await win.goto(`${ORIGIN}/dashboard`); await settle(win); await win.click('#unfinishedList .dash-hist-row'); await win.waitForURL(/resume=1/); await settle(win); s = await amState(); ok(s.ids === '1,2,4' && s.answers === '{"2":1}', `${when}: closed and opened again it goes on without it ${JSON.stringify(s)}`);
    await win.click('.am-showall'); await pause(400); await flip(3); await win.click('.am-showall'); await pause(400); s = await amState(); ok(s.ids === '1,2,3,4' && s.count === '1 / 4' && s.total === '#4', `${when}: switched on again, it is back in its place`);
    await win.click('.am-showall'); await pause(400); await flip(1); await flip(2); await flip(3); s = await amState(); ok(s.switches === '000x' && s.count === '0 / 1', `${when}: the last one has to stay ${JSON.stringify(s)}`);
    await win.evaluate(() => { window._testPrefs = { ...window._testPrefs, test_layout: 'single' }; applyLayout(); }); await pause(200); await win.click('.am-showall'); await pause(400); ok(await win.evaluate(() => singleIdx === 0 && document.querySelectorAll('.q-active').length === 1 && allQuestions[0].id === 4), `${when}: one question at a time: stands on the one that is left`);
    await win.click('.am-showall'); await pause(400); for (const id of [1, 2, 3]) { await win.evaluate((i) => showSingle(allQuestions.findIndex((q) => q.id === i)), id); await flip(id); } ok((await amState()).switches === '1111', `${when}: all of them are back`);
    await win.click('#lbl_3_1'); await pause(300);
  }
  await forget();
  srv = await serve(db, 'keep'); await pause(9000);

  // too long without internet: a warning, then the screen for renewing, with the reply from the phone
  await stop(srv);
  const later = (days) => app.evaluate((_e, d) => { global.realNow = global.realNow || Date.now; Date.now = () => global.realNow() + d * 86400e3; }, days);
  await forget(); await later(22); await win.goto(`${ORIGIN}/dashboard`); await settle(win);
  ok(/Свържи се с интернет до \d\d\.\d\d\.\d{4}/.test(await win.textContent('#flash-container')), '22 days without internet: a warning with the last day');
  await win.screenshot({ path: path.join(OUT, 'check-warning.png') });
  await win.goto(`${ORIGIN}/test/${T}`); await settle(win); ok(win.url().includes('/test/'), 'solving still works on day 22');
  await later(31); await win.goto(`${ORIGIN}/test/${T}`).catch(() => {}); await win.waitForSelector('.card .btn.solid', { timeout: 15000 });
  await win.screenshot({ path: path.join(OUT, 'renew.png') });
  ok(true, '31 days without internet: solving opens the screen for renewing');
  ok(!(await bars()), 'the screen of the program itself keeps its title bar');
  ok(!(await win.$('input.field')), 'and it asks only for internet');
  srv = await serve(db, 'keep'); await pause(2000); await win.click('.card .btn.solid'); await win.waitForSelector('.dash-tests-count', { timeout: 40000 }); await pause(9000);
  await win.goto(`${ORIGIN}/test/${T}`); await settle(win); ok(win.url().includes('/test/') && await win.evaluate(() => !!window.TEST_DATA), 'connected again: solving works');
  await later(0); await pause(8500);

  // another computer: asks first, then this one is locked
  const other = await launch(path.join(dir, 'ud2'), 'b'); const w3 = await other.firstWindow();
  await w3.waitForSelector('input.field');
  await w3.fill('input.field', JSON.parse(await (await fetch(`${ORIGIN}/_e2e/code`)).text()).code); await w3.keyboard.press('Enter');
  await w3.waitForFunction(() => document.querySelectorAll('.card .btn').length === 2 && !document.querySelector('input.field'), null, { timeout: 20000 });
  await w3.screenshot({ path: path.join(OUT, 'move.png') });
  await win.goto(`${ORIGIN}/dashboard`); await settle(win); ok(win.url().startsWith(ORIGIN), 'another computer: nothing changes before the user agrees');
  await w3.click('.btn.solid'); await w3.waitForURL(`${ORIGIN}/dashboard`, { timeout: 40000 }); ok(true, 'the account works on the new computer at once');
  await app.evaluate(({ app: a, BrowserWindow }) => a.emit('browser-window-focus', {}, BrowserWindow.getAllWindows()[0]));
  await win.waitForSelector('p.error', { timeout: 20000 }); await win.screenshot({ path: path.join(OUT, 'blocked.png') });
  ok(/преместен|moved/.test(await win.textContent('p.error')) && !fs.readdirSync(path.join(ud, 'data')).some((f) => /^(test|img|page|site)-/.test(f)), 'the old computer is locked, says why, and its tests are gone');
  await app.close(); app = other; win = w3; const ud2 = path.join(dir, 'ud2');
  // log out for good
  await app.evaluate(({ dialog }) => { dialog.showMessageBox = async () => ({ response: 0 }); });
  await win.goto(`${ORIGIN}/history`).catch(() => {}); await win.evaluate(() => { window.location.href = '/logout'; }); await win.waitForSelector('input.field', { timeout: 20000 });
  ok(!fs.readdirSync(path.join(ud2, 'data')).some((f) => /^(test|img|page|site)-/.test(f)), 'Log out: the computer is disconnected and the downloaded tests are gone');

  ok(!errors.length, `no JavaScript errors${errors.length ? `: ${errors.slice(0, 5).join(' | ')}` : ''}`);
  await app.close(); await browser.close(); srv.p.kill('SIGKILL');
  console.log(failed ? `${failed} FAILED` : 'ALL OK', '- screenshots in', OUT);
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
