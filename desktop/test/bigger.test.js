'use strict';
/* The text of the program is 2px larger than on the website (src/site/bigger.js). */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { bigger, biggerBody } = require('../src/site/bigger');

test('bigger: every fixed size grows by 2px, sizes that follow another one are left alone', () => {
  const css = (x) => bigger('text/css', x);
  assert.equal(css('a{font-size:14px}b{font-size: 12.5px !important;}'), 'a{font-size:16px}b{font-size: 14.5px !important;}');
  assert.equal(css('a{font-size:.875rem}'), 'a{font-size:calc(.875rem + 2px)}');
  assert.equal(css('a{font-size:clamp(14px,1vw,20px)}'), 'a{font-size:calc(clamp(14px,1vw,20px) + 2px)}');
  assert.equal(css('a{font-size:var(--q, 12px)}'), 'a{font-size:calc(var(--q, 12px) + 2px)}');
  assert.equal(css("a{font: 700 16px 'Inter'}"), "a{font: 700 18px 'Inter'}");
  for (const same of ['a{font-size:inherit}', 'a{font-size:0}', 'a{font-size:1.2em}', 'a{font-size:80%}', 'a{font:inherit}', 'a{width:14px}']) assert.equal(css(same), same);
  assert.equal(bigger('text/html', '<p style="font-size:12px;color:red">14px</p>'), '<p style="font-size:14px;color:red">14px</p>');
  assert.equal(bigger('text/javascript', "x.style.fontSize = '13px'; s = `a{font-size: calc(${q}px * var(--k, 1)) !important}`"), "x.style.fontSize = '15px'; s = `a{font-size: calc(calc(${q}px * var(--k, 1)) + 2px) !important}`");
  const png = Buffer.from([1, 2]); assert.equal(biggerBody('image/png', png), png); assert.equal(biggerBody('text/css', null), null);
});

test('bigger: the scripts of the website stay valid', () => {
  const dir = path.join(__dirname, '../../app/static/js');
  for (const f of fs.readdirSync(dir).filter((n) => n.endsWith('.js'))) { const src = fs.readFileSync(path.join(dir, f), 'utf8'); if (!/^\s*(import|export) /m.test(src)) new Function(bigger('text/javascript', src)); }
});
