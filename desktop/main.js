'use strict';
/* MARADTEST for Windows - Electron main process. It only connects the window to src/core/service.js and keeps the
   window locked down: no Node in the page, no navigation, no pop-ups, no permissions, one instance. */
const { app, BrowserWindow, ipcMain, safeStorage, session, Menu, dialog } = require('electron');
const path = require('node:path');
const os = require('node:os');
const { pathToFileURL } = require('node:url');
const config = require('./app.config.json');
const { Vault } = require('./src/core/vault');
const { createApi } = require('./src/core/api');
const { AppService } = require('./src/core/service');
const { loadOrCreateKey } = require('./src/main/keystore');

const RENDERER_DIR = path.join(__dirname, 'renderer');
const RENDERER_URL = pathToFileURL(RENDERER_DIR).href;
const REFRESH_EVERY_MS = 15 * 60 * 1000;

let win = null;
let service = null;
let updater = null;

function serverUrl() {
  // a test server can be chosen only by a program that is NOT installed (npm start), never by an installed one
  return (!app.isPackaged && process.env.MARADTEST_SERVER_URL) || config.serverUrl;
}

function senderAllowed(event) {
  const url = event.senderFrame ? event.senderFrame.url : '';
  return url.startsWith(RENDERER_URL);
}

function handle(channel, fn) {
  ipcMain.handle(channel, async (event, ...args) => {
    if (!senderAllowed(event)) return { ok: false, error: 'forbidden' };
    try {
      return { ok: true, data: await fn(event, ...args) };
    } catch (err) {
      return { ok: false, error: (err && (err.code || err.message)) || 'error', status: err && err.status };
    }
  });
}

function notifyStatus() {
  if (win && !win.isDestroyed()) win.webContents.send('status-changed', service.status());
}

function registerIpc() {
  handle('status', () => service.status());
  handle('history', () => service.history());
  handle('locale', () => app.getLocale());
  handle('version', () => app.getVersion());
  handle('link', (_e, code) => service.link(code));
  handle('unlink', () => service.unlink());
  handle('refresh', () => service.refresh());
  handle('download', (event, id) => service.download(Number(id), (p) => event.sender.send('download-progress', { id: Number(id), ...p })));
  handle('remove', (_e, id) => service.removeTest(Number(id)));
  handle('start', (_e, id, mode) => service.startSession(Number(id), String(mode)));
  handle('answer', (_e, sid, qid, idx) => service.answer(String(sid), Number(qid), Number(idx)));
  handle('abort', (_e, sid) => { service.abort(String(sid)); });
  handle('finish', async (_e, sid) => { const out = await service.finish(String(sid)); notifyStatus(); return out; });
  handle('image', (_e, testId, ref) => service.getImage(Number(testId), String(ref)));
  handle('set-lang', (_e, lang) => { service.setLang(lang); return service.status(); });
  handle('install-update', () => { if (updater) updater.quitAndInstall(); });
}

function createWindow() {
  win = new BrowserWindow({
    width: 1100, height: 760, minWidth: 360, minHeight: 520, show: false, backgroundColor: '#071a2e', title: 'MARADTEST',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true,
      webSecurity: true, devTools: !app.isPackaged, spellcheck: false,
    },
  });
  win.once('ready-to-show', () => win.show());
  win.webContents.on('will-navigate', (e) => e.preventDefault());
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  win.loadFile(path.join(RENDERER_DIR, 'index.html'));
}

function startUpdater() {
  if (!app.isPackaged) return;
  try {
    ({ autoUpdater: updater } = require('electron-updater'));
    updater.autoDownload = true;
    updater.on('error', () => {});
    updater.on('update-downloaded', () => { if (win && !win.isDestroyed()) win.webContents.send('update-ready'); });
    updater.checkForUpdates().catch(() => {});
  } catch (err) { updater = null; }
}

function backgroundRefresh() {
  if (!service || !service.status().linked) return;
  service.refresh().then(notifyStatus, notifyStatus);
}

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.focus(); } });
  app.whenReady().then(async () => {
    Menu.setApplicationMenu(null);
    session.defaultSession.setPermissionRequestHandler((_wc, _perm, cb) => cb(false));
    session.defaultSession.setPermissionCheckHandler(() => false);
    const dataDir = path.join(app.getPath('userData'), 'data');
    try {
      const key = await loadOrCreateKey(app.getPath('userData'), safeStorage);
      const vault = new Vault(dataDir, key);
      service = new AppService({
        vault, hostLabel: os.hostname().slice(0, 80),
        apiFactory: (getToken) => createApi({ baseUrl: serverUrl(), getToken }),
      });
    } catch (err) {
      dialog.showErrorBox('MARADTEST', err.message === 'no_secure_storage'
        ? 'Windows secure storage is not available for this user, so tests cannot be stored safely.'
        : `The program cannot start: ${err.message}`);
      app.quit();
      return;
    }
    registerIpc();
    createWindow();
    startUpdater();
    backgroundRefresh();
    setInterval(backgroundRefresh, REFRESH_EVERY_MS);
    app.on('browser-window-focus', backgroundRefresh);
  });
  app.on('window-all-closed', () => app.quit());
}
