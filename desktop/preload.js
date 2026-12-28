'use strict';
/* The only door between the page and the program: a few named calls, no Node, no raw ipcRenderer in the page. */
const { contextBridge, ipcRenderer } = require('electron');

const call = (channel, ...args) => ipcRenderer.invoke(channel, ...args);
const subscribe = (channel, cb) => {
  const listener = (_event, payload) => cb(payload);
  ipcRenderer.on(channel, listener);
  return () => ipcRenderer.removeListener(channel, listener);
};

// the program's own screen only: the pages of the website get no door to the program
if (window.location.protocol === 'file:') {
  contextBridge.exposeInMainWorld('maradtest', {
    status: () => call('status'),
    locale: () => call('locale'),
    version: () => call('version'),
    link: (code, confirmed) => call('link', code, confirmed),
    setup: (choice) => call('setup', choice),
    setLang: (lang) => call('set-lang', lang),
    takeKey: () => call('take-key'),
    renewInfo: () => call('renew-info'),
    renew: (reply) => call('renew', reply),
    refresh: () => call('refresh'),
    clipboardKey: () => call('clipboard-key'),
    download: (id) => call('download', id),
    syncSite: () => call('sync-site'),
    openSite: () => call('open-site'),
    onStatus: (cb) => subscribe('status-changed', cb),
  });
}
