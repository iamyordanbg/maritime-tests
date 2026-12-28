'use strict';
/* The first thing that runs: starts the newest version of the program that is on this computer (engine.js) and nothing else. */
const { app } = require('electron');
const Module = require('node:module');
const path = require('node:path');
const { EngineStore } = require('./engine');

if (!app.requestSingleInstanceLock()) app.quit();
else {
  const engine = new EngineStore({ dir: path.join(app.getPath('userData'), 'engine'), root: __dirname, version: require('./src/version.json').version });
  const folder = engine.choose();
  // what does not come from the website: its address and the libraries of the installed program
  global.maradtestHost = { config: require('./app.config.json'), engine };
  process.env.NODE_PATH = path.join(__dirname, 'node_modules');
  Module._initPaths();
  delete process.env.NODE_PATH;
  try { require(path.join(folder, 'main.js')); } catch (err) {
    if (folder === __dirname) throw err;
    engine.reject(engine.running);
    app.relaunch();
    app.exit(0);
  }
}
