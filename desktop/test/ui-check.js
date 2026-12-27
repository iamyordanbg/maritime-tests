'use strict';
/* Manual UI check (not part of `npm test`: needs Playwright). Runs the REAL screens in a browser, connected to the REAL
   core and the REAL server through the same bridge contract as preload.js, and takes screenshots.
   Usage:  NODE_PATH=$(npm root -g) node test/ui-check.js <output folder> */
const { chromium } = require('playwright');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const { createApi } = require('../src/core/api');
const { AppService } = require('../src/core/service');
const { tmpVault } = require('./helpers');

const OUT = process.argv[2] || os.tmpdir();
const PORT = 5600 + Math.floor(Math.random() * 90);
const BASE = `http://127.0.0.1:${PORT}`;

function startServer() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'maradtest-ui-'));
  return new Promise((resolve, reject) => {
    const proc = spawn('python3', ['-I', path.join(__dirname, 'e2e_server.py'), String(PORT), path.join(dir, 'ui.db')], { stdio: ['ignore', 'pipe', 'pipe'] });
    let buf = '';
    proc.stdout.on('data', (d) => { buf += d; const m = buf.match(/READY (.*)\n/); if (m) resolve({ proc, info: JSON.parse(m[1]) }); });
    proc.on('exit', (c) => reject(new Error(`server stopped ${c}`)));
    setTimeout(() => reject(new Error('server timeout')), 40000);
  });
}

async function openApp(browser, width, height, service, events) {
  const ctx = await browser.newContext({ viewport: { width, height }, locale: 'bg-BG' });
  const page = await ctx.newPage();
  const wrap = async (fn) => { try { return { ok: true, data: await fn() }; } catch (e) { return { ok: false, error: e.code || e.message, status: e.status }; } };
  await page.exposeFunction('__call', (channel, ...a) => wrap(async () => {
    switch (channel) {
      case 'status': return service.status();
      case 'history': return service.history();
      case 'locale': return 'bg-BG';
      case 'version': return '0.1.0';
      case 'link': return service.link(a[0]);
      case 'unlink': return service.unlink();
      case 'refresh': return service.refresh();
      case 'download': return service.download(a[0], (p) => page.evaluate((x) => window.__emit('download-progress', x), { id: a[0], ...p }).catch(() => {}));
      case 'remove': return service.removeTest(a[0]);
      case 'start': return service.startSession(a[0], a[1]);
      case 'answer': return service.answer(a[0], a[1], a[2]);
      case 'finish': return service.finish(a[0]);
      case 'abort': return service.abort(a[0]);
      case 'image': return service.getImage(a[0], a[1]);
      case 'set-lang': service.setLang(a[0]); return service.status();
      default: throw new Error('unknown');
    }
  }));
  await page.addInitScript(() => {
    const subs = {};
    window.__emit = (ch, p) => (subs[ch] || []).forEach((cb) => cb(p));
    const on = (ch) => (cb) => { (subs[ch] = subs[ch] || []).push(cb); return () => {}; };
    const c = (ch) => (...a) => window.__call(ch, ...a);
    window.maradtest = {
      status: c('status'), history: c('history'), locale: c('locale'), version: c('version'), link: c('link'), unlink: c('unlink'),
      refresh: c('refresh'), download: c('download'), remove: c('remove'), start: c('start'), answer: c('answer'), finish: c('finish'), abort: c('abort'),
      image: c('image'), setLang: c('set-lang'), installUpdate: c('install-update'),
      onProgress: on('download-progress'), onStatus: on('status-changed'), onUpdateReady: on('update-ready'),
    };
  });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto('file://' + path.resolve(__dirname, '../renderer/index.html'));
  return { ctx, page, errors };
}

async function noHorizontalScroll(page, label) {
  const [sw, cw] = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
  assert.ok(sw <= cw, `${label}: horizontal scroll (${sw} > ${cw})`);
}

async function smallTargets(page, label) {
  const bad = await page.evaluate(() => [...document.querySelectorAll('button, select, input')].filter((e) => e.offsetParent && e.getBoundingClientRect().height < 36).map((e) => e.textContent.slice(0, 20)));
  assert.deepEqual(bad, [], `${label}: tap targets below 36px`);
}

(async () => {
  const { proc, info } = await startServer();
  const browser = await chromium.launch();
  try {
    for (const [name, w, h] of [['phone320', 320, 640], ['phone390', 390, 844], ['tablet768', 768, 1000], ['desktop1280', 1280, 800]]) {
      await fetch(`${BASE}/_e2e/reset/20`);
      const { vault } = tmpVault();
      const service = new AppService({ vault, hostLabel: 'CAPTAIN-PC', apiFactory: (g) => createApi({ baseUrl: BASE, getToken: g }) });
      const { ctx, page, errors } = await openApp(browser, w, h, service);
      const shot = (n) => page.screenshot({ path: path.join(OUT, `desktop-${name}-${n}.png`) });

      await page.waitForSelector('input.field');
      await noHorizontalScroll(page, `${name} link`); await smallTargets(page, `${name} link`);
      await shot('1-link');
      await page.fill('input.field', 'AAAA-AAAA');
      await page.click('button.btn.solid');
      await page.waitForSelector('.error');
      assert.match(await page.textContent('.error'), /грешен|изтекъл/);
      const code = JSON.parse(await (await fetch(`${BASE}/_e2e/code`)).text()).code;
      await page.fill('input.field', code);
      await page.click('button.btn.solid');
      await page.waitForSelector('article.card');
      await noHorizontalScroll(page, `${name} library`); await smallTargets(page, `${name} library`);
      await shot('2-library');

      await page.click('article.card button:has-text("Свали")');
      await page.waitForSelector('article.card button:has-text("Тест")');
      await shot('3-downloaded');

      await page.click('article.card button:has-text("Тест")');
      await page.waitForSelector('.q-text');
      await page.waitForSelector('img.q-image[src^="data:image/png"]');
      await noHorizontalScroll(page, `${name} question`); await smallTargets(page, `${name} question`);
      await page.click('.option >> nth=1');
      assert.ok(await page.locator('.option.wrong').count() === 1 && await page.locator('.option.right').count() === 1);
      await shot('4-question');
      await page.click('button:has-text("Изход")');
      await page.click('.panel button:has-text("Изход")');
      await page.waitForSelector('article.card');
      assert.equal(service.history().length, 0, 'leaving a run saves nothing');
      await page.click('article.card button:has-text("Тест")');
      await page.waitForSelector('.q-text');
      await page.click('.option >> nth=1');
      for (let i = 0; i < 3; i++) { await page.click('button:has-text("Напред")'); await page.click('.option >> nth=0'); }
      await page.click('button:has-text("Завърши")');
      await page.click('.panel button:has-text("Завърши")');
      await page.waitForSelector('.score', { timeout: 8000 }).catch(async (e) => { console.log('PAGE TEXT:', (await page.textContent('body')).slice(0, 400), 'ERRORS:', JSON.stringify(errors)); await shot('debug'); throw e; });
      assert.equal(await page.textContent('.score'), '75%');
      assert.match(await page.textContent('main'), /Неиздържан/);
      await noHorizontalScroll(page, `${name} result`);
      await shot('5-result');

      await page.click('button.tab:has-text("История")');
      await page.waitForSelector('.table .tr');
      await noHorizontalScroll(page, `${name} history`);
      await shot('6-history');
      await page.click('button.tab:has-text("Настройки")');
      await page.waitForSelector('select.field');
      await noHorizontalScroll(page, `${name} settings`); await smallTargets(page, `${name} settings`);
      await shot('7-settings');
      await page.selectOption('select.field', 'en');
      await page.waitForSelector('h1:has-text("Settings")');

      assert.deepEqual(errors.filter((e) => !/Failed to load resource/.test(e)), [], `${name}: page errors`);
      await ctx.close();
    }
    console.log('UI CHECK OK');
  } finally {
    await browser.close();
    proc.kill();
  }
})().catch((e) => { console.error(e); process.exit(1); });
