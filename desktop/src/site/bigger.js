'use strict';
/*
 * The text of the website is 2px larger in the program than in a browser. Styles, pages and scripts pass through the program
 * on their way to the window (gateway.js), and every font size in them is raised here - with internet and without. Sizes that
 * follow another size (em, %, inherit) grow with it and are left alone.
 */
const PLUS = 2;

function raised(value) {
  const v = value.trim();
  const px = v.match(/^(\d*\.?\d+)px$/);
  if (px) return Number(px[1]) ? `${Number(px[1]) + PLUS}px` : v;
  if (/--p[wh]\b/.test(v)) return v;                         // drawings that are scaled as a whole
  return /\d(px|rem|vw)|var\(/.test(v) || /\$\{\w+\}px/.test(v) ? `calc(${v} + ${PLUS}px)` : v;
}

const SIZE = /(font-size:\s*)((?:\$\{\w+\}|[^;}"'`!{<])+)/g;          // ${name} : a value put in by a script
const SHORT = /(\bfont:\s*(?:[\w]+\s+)*?)(\d*\.?\d+)px/g;
const SCRIPT = /(\.fontSize\s*=\s*['"])(\d+)px/g;

function bigger(type, text) {
  const sizes = text.replace(SIZE, (_m, name, value) => name + raised(value) + (/\s$/.test(value) ? ' ' : ''));
  return type.includes('javascript') ? sizes.replace(SCRIPT, (_m, a, n) => `${a}${Number(n) + PLUS}px`) : sizes.replace(SHORT, (_m, a, n) => `${a}${Number(n) + PLUS}px`);
}

const TEXT_TYPE = /^(text\/(css|html|javascript)|application\/javascript)/;

/** The body of an answer for the window: bytes in, bytes or text out. */
function biggerBody(type, body) {
  return body && TEXT_TYPE.test(type || '') ? bigger(type, Buffer.from(body).toString('utf8')) : body;
}

module.exports = { bigger, biggerBody };
