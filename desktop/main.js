'use strict';
/* MARADTEST for Windows - Electron main process. It only connects the window to src/core/service.js and keeps the
   window locked down: no Node in the page, only the website and the program's own screen, no permissions, one instance. */
const { app, BrowserWindow, ipcMain, safeStorage, session, shell, Menu, dialog, clipboard } = require('electron');
const path = require('node:path');
const os = require('node:os');
const { pathToFileURL } = require('node:url');
const config = require('./app.config.json');
const { Vault } = require('./src/core/vault');
const { createApi } = require('./src/core/api');
const { AppService } = require('./src/core/service');
const { loadOrCreateKey } = require('./src/main/keystore');
const { syncMirror } = require('./src/site/mirror');
const { OfflineSite } = require('./src/site/offline');
const { Gateway } = require('./src/main/gateway');
const { machineHash } = require('./src/main/machine');
const { PROTOCOL, parseLinkUrl, findLinkArg } = require('./src/core/linkurl');

const RENDERER_DIR = path.join(__dirname, 'renderer');          // the lighthouse screen (linking and starting); everything else is the website
const LINK_PAGE = pathToFileURL(path.join(RENDERER_DIR, 'index.html')).href;
const REFRESH_EVERY_MS = 15 * 60 * 1000;

let win = null;
let service = null;
let updater = null;
let api = null;
let gateway = null;
let offline = null;

// tests can pretend to be another computer, an installed program cannot
const machineId = async () => (!app.isPackaged && process.env.MARADTEST_TEST_MACHINE) || machineHash();

function serverUrl() {
  // a test server can be chosen only by a program that is NOT installed (npm start), never by an installed one
  return (!app.isPackaged && process.env.MARADTEST_SERVER_URL) || config.serverUrl;
}

function senderAllowed(event) {
  const url = event.senderFrame ? event.senderFrame.url : '';
  return url.split('?')[0] === LINK_PAGE;            // only the program's own screen may use the bridge, never a page of the website
}

function handle(channel, fn) {
  ipcMain.handle(channel, async (event, ...args) => {
    if (!senderAllowed(event)) return { ok: false, error: 'forbidden' };
    try {
      return { ok: true, data: await fn(event, ...args) };
    } catch (err) {
      return { ok: false, error: (err && (err.code || err.message)) || 'error', status: err && err.status, info: err && err.info };
    }
  });
}

function notifyStatus() {
  if (win && !win.isDestroyed()) win.webContents.send('status-changed', service.status());
}

function registerIpc() {
  handle('status', () => service.status());
  handle('locale', async () => (await gateway.cookies()).landing_lang || app.getLocale());          // the language chosen on the website, else the one of Windows
  handle('version', () => app.getVersion());
  handle('link', (_e, code, confirmed) => service.link(code, confirmed === true));
  handle('take-key', () => { const k = keyToLink; keyToLink = null; return k; });
  handle('renew-info', () => ({ ...service.renewInfo(), host: new URL(serverUrl()).host }));
  handle('renew', (_e, reply) => service.renew(reply));
  handle('refresh', () => service.refresh());
  // The key the user just copied on the website (only a well-formed key leaves here, never other clipboard text).
  handle('clipboard-key', () => {
    const text = String(clipboard.readText() || '').trim();
    return KEY_RE.test(text) ? text : parseLinkUrl(text);
  });
  handle('download', (_e, id) => service.download(Number(id)));
  handle('sync-site', () => syncSite());
  handle('open-site', () => openSite());
}

const siteDir = () => path.join(app.getPath('userData'), 'site');
const origin = () => new URL(serverUrl()).origin;
const onSite = () => !!win && !win.isDestroyed() && win.webContents.getURL().startsWith(`${origin()}/`);
let siteSync = null;

/** Brings the offline copy up to date: files of the website, data of the account, pages that only show data. */
function syncSite() {
  if (!siteSync) {
    siteSync = (async () => {
      await gateway.sendChoices();
      const changed = await syncMirror({ api, dir: siteDir() });
      const lang = (await gateway.cookies()).landing_lang;
      service.saveContext(await api.siteContext(lang));
      offline.reset();
      gateway.saveSnapshots().then(() => gateway.saveFonts(offline.fontSheets(), win.webContents.getUserAgent())).catch(() => {});
      if (changed) showNewVersion();
      return true;
    })().finally(() => { siteSync = null; });
  }
  return siteSync;
}

/** The website was changed: the open page is loaded again at once, except while a test is being solved or something is being typed. */
async function showNewVersion() {
  if (!onSite() || new URL(win.webContents.getURL()).pathname.startsWith('/test/')) return;
  const typing = await win.webContents.executeJavaScript("!!document.querySelector('input:focus, textarea:focus')").catch(() => true);
  if (!typing) win.webContents.reload();
}

/** Opens the website in the window. When neither the server nor the copy on this computer can show it, the reason goes to the lighthouse screen. */
async function openSite() {
  if (!offline.ready) {
    let signedIn;
    try { signedIn = await gateway.signIn(); } catch (err) { throw new Error('offline'); }
    if (!signedIn) throw new Error('not_configured');
  }
  gateway.markEntry();
  return win.loadURL(`${origin()}/dashboard`).catch(() => {});
}

/** The lighthouse screen. view: 'start' = bring everything up to date and open the website; 'link' = link with keyToLink; 'renew'; none = wait for the user. */
function openLinkPage(view) { if (win && !win.isDestroyed()) win.loadFile(path.join(RENDERER_DIR, 'index.html'), view ? { query: { view } } : {}); }

/** A linked computer goes straight to the website; the lighthouse screen is for the first time and for what cannot be shown. */
async function start() {
  if (!service.status().linked) { openLinkPage(); return; }
  if (!offline.ready) { openLinkPage('start'); return; }
  await openSite();
  backgroundRefresh();
}

/** "Log out" of the website = this computer is disconnected from the account. gone = the server already ended the link. */
let leaving = false;
async function logout(gone) {
  if (leaving) return;
  leaving = true;
  try {
    if (!gone) {
      const bg = (await gateway.cookies()).landing_lang !== 'en';
      const waiting = service.pendingRuns().length;
      const ask = await dialog.showMessageBox(win, {
        type: 'question', defaultId: 1, cancelId: 1, title: 'MARADTEST', buttons: bg ? ['Изход', 'Отказ'] : ['Log out', 'Cancel'],
        message: bg ? 'Да изляза ли от акаунта на този компютър?' : 'Log out of the account on this computer?',
        detail: (bg ? 'Изтеглените тестове се изтриват от компютъра. За да влезеш пак, ще трябва нов ключ от сайта.' : 'The downloaded tests are deleted from this computer. To sign in again you need a new key from the website.')
          + (waiting ? (bg ? ` Решени без интернет и още неизпратени: ${waiting}. Те остават.` : ` Solved without internet and not sent yet: ${waiting}. They are kept.`) : ''),
      });
      if (ask.response !== 0) return;
    }
    await service.unlink();
    await win.webContents.session.clearStorageData({ storages: ['cookies'] });
    offline.reset();
    openLinkPage();
  } finally { leaving = false; }
}

const WEB = { contextIsolation: true, nodeIntegration: false, sandbox: true, webSecurity: true, spellcheck: false };

/** Same rules for every window: the website and the program's own screen inside, anything else in the user's browser. */
function guardWindow(w) {
  const wc = w.webContents;
  wc.on('will-navigate', (e) => {
    const url = e.url;
    if (url.startsWith(`${origin()}/`)) return;
    e.preventDefault();
    if (url.startsWith(`${PROTOCOL}:`)) handleLinkUrl(url);
    else if (/^(https|mailto):/.test(url)) shell.openExternal(url);
  });
  wc.setWindowOpenHandler(({ url }) => {
    if (url.startsWith(`${origin()}/`)) return { action: 'allow', overrideBrowserWindowOptions: { width: 1100, height: 760, backgroundColor: '#071a2e', autoHideMenuBar: true, webPreferences: { ...WEB, devTools: !app.isPackaged } } };
    if (/^(https|mailto):/.test(url)) shell.openExternal(url);
    return { action: 'deny' };
  });
  wc.on('did-create-window', (child) => guardWindow(child));
  wc.on('before-input-event', (e, input) => {
    if (input.type !== 'keyDown') return;
    if (input.key === 'F5' || ((input.control || input.meta) && input.code === 'KeyR')) { e.preventDefault(); wc.reload(); }
    else if (input.alt && input.key === 'ArrowLeft' && wc.navigationHistory.canGoBack()) { e.preventDefault(); wc.navigationHistory.goBack(); }
  });
}

function createWindow() {
  win = new BrowserWindow({
    width: 1280, height: 800, minWidth: 360, minHeight: 520, show: false, backgroundColor: '#071a2e', title: 'MARADTEST',
    webPreferences: { ...WEB, preload: path.join(__dirname, 'preload.js'), devTools: !app.isPackaged },
  });
  win.once('ready-to-show', () => win.show());
  guardWindow(win);
}

function startUpdater() {
  if (!app.isPackaged) return;
  try {
    ({ autoUpdater: updater } = require('electron-updater'));
    updater.autoDownload = true;          // a downloaded version is installed when the program is closed
    updater.on('error', () => {});
    updater.checkForUpdates().catch(() => {});
  } catch (err) { updater = null; }
}

function backgroundRefresh() {
  if (!service || !service.status().linked) return;
  refreshAll().then(notifyStatus, notifyStatus);
}

let refreshing = null;
/** Sends what was solved offline, renews the licence, downloads new or changed tests, then the offline copy of the website. */
function refreshAll() {
  if (!refreshing) {
    refreshing = (async () => {
      try {
        await service.refresh();
        for (const t of service.status().tests) if ((!t.downloaded || t.updateAvailable) && !['expired', 'clock'].includes(t.access)) await service.download(t.id);
        await syncSite();
      } catch (err) {
        if (err && err.status === 401 && onSite()) await logout(true);           // unlinked on the website
        throw err;
      }
    })().finally(() => { refreshing = null; });
  }
  return refreshing;
}
let solvedTimer = null;
function refreshSoon() { clearTimeout(solvedTimer); solvedTimer = setTimeout(backgroundRefresh, 1500); }

// ---- link from the website: maradtest://link?key=XXXX (the "Open in the program" button) -------------------------
// Only a well-formed key is accepted, and the user is always asked first: a web page could otherwise tie this program to someone else's account.
let pendingLinkKey = null;
let keyToLink = null;                          // the key the lighthouse screen links with next
const KEY_RE = /^[A-HJ-NP-Z2-9]{20}$/;          // the alphabet and length the server generates

async function handleLinkUrl(raw) {
  const key = parseLinkUrl(raw);
  if (!key) return;
  if (!service || !win) { pendingLinkKey = key; return; }          // the program is still starting: done when it is ready
  if (win.isMinimized()) win.restore();
  win.focus();
  const ask = await dialog.showMessageBox(win, {
    type: 'question', buttons: ['Link', 'Cancel'], defaultId: 0, cancelId: 1, title: 'MARADTEST',
    message: 'Link this program to your MARADTEST account?',
    detail: service.status().linked ? 'It is linked to an account now; that link will be replaced.' : undefined,
  });
  if (ask.response !== 0) return;
  keyToLink = key;
  openLinkPage('link');
}

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on('second-instance', (_e, argv) => {
    if (win) { if (win.isMinimized()) win.restore(); win.focus(); }
    const link = findLinkArg(argv);
    if (link) handleLinkUrl(link);
  });
  app.on('open-url', (e, url) => { e.preventDefault(); handleLinkUrl(url); });                  // macOS
  pendingLinkKey = parseLinkUrl(findLinkArg(process.argv));                                      // the program was started by the link
  app.whenReady().then(async () => {
    Menu.setApplicationMenu(null);
    session.defaultSession.setPermissionRequestHandler((_wc, _perm, cb) => cb(false));
    session.defaultSession.setPermissionCheckHandler(() => false);
    const dataDir = path.join(app.getPath('userData'), 'data');
    try {
      const key = await loadOrCreateKey(app.getPath('userData'), safeStorage);
      const vault = new Vault(dataDir, key);
      service = new AppService({
        vault, hostLabel: os.hostname().slice(0, 80), machineHash: machineId,
        apiFactory: (getToken) => { api = createApi({ baseUrl: serverUrl(), getToken, timeoutMs: 30000 }); return api; },
      });
      offline = new OfflineSite({ service, dir: siteDir() });
      gateway = new Gateway({
        ses: session.defaultSession, origin: origin(), getToken: () => service.state.token, offline, service, cacheDir: path.join(app.getPath('userData'), 'web-cache'),
        onLogout: (gone) => { logout(gone); }, onNoPages: () => openLinkPage(), onRenew: () => openLinkPage('renew'), onReload: backgroundRefresh, onExternal: (url) => shell.openExternal(url), onSolved: refreshSoon,
      });
      gateway.install();
    } catch (err) {
      dialog.showErrorBox('MARADTEST', err.message === 'no_secure_storage'
        ? 'Windows secure storage is not available for this user, so tests cannot be stored safely.'
        : `The program cannot start: ${err.message}`);
      app.quit();
      return;
    }
    registerIpc();
    createWindow();
    if (app.isPackaged) app.setAsDefaultProtocolClient(PROTOCOL);
    if (pendingLinkKey) { const k = pendingLinkKey; pendingLinkKey = null; win.webContents.once('did-finish-load', () => handleLinkUrl(PROTOCOL + '://link?key=' + k)); }
    start();
    startUpdater();
    setInterval(() => { if (onSite()) backgroundRefresh(); }, REFRESH_EVERY_MS);
    app.on('browser-window-focus', () => { if (onSite()) backgroundRefresh(); });
  });
  app.on('window-all-closed', () => app.quit());
}
