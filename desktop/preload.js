'use strict';
/* The only door between the page and the program: a few named calls, no Node, no raw ipcRenderer in the page. */
const { contextBridge, ipcRenderer } = require('electron');

const call = (channel, ...args) => ipcRenderer.invoke(channel, ...args);
const subscribe = (channel, cb) => {
  const listener = (_event, payload) => cb(payload);
  ipcRenderer.on(channel, listener);
  return () => ipcRenderer.removeListener(channel, listener);
};

contextBridge.exposeInMainWorld('maradtest', {
  status: () => call('status'),
  history: () => call('history'),
  locale: () => call('locale'),
  version: () => call('version'),
  link: (code) => call('link', code),
  unlink: () => call('unlink'),
  refresh: () => call('refresh'),
  download: (id) => call('download', id),
  remove: (id) => call('remove', id),
  start: (id, mode) => call('start', id, mode),
  answer: (sessionId, questionId, optionIndex) => call('answer', sessionId, questionId, optionIndex),
  finish: (sessionId) => call('finish', sessionId),
  abort: (sessionId) => call('abort', sessionId),
  image: (testId, ref) => call('image', testId, ref),
  setLang: (lang) => call('set-lang', lang),
  installUpdate: () => call('install-update'),
  onProgress: (cb) => subscribe('download-progress', cb),
  onStatus: (cb) => subscribe('status-changed', cb),
  onUpdateReady: (cb) => subscribe('update-ready', cb),
});
