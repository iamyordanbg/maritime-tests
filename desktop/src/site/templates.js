'use strict';
/* Draws the website's own Jinja templates (synced from the server) in the program. The templates are not changed:
   this file only teaches nunjucks the parts of Jinja / Python that they use. */
const fs = require('node:fs');
const path = require('node:path');
const nunjucks = require('nunjucks');

nunjucks.installJinjaCompat();

// nunjucks names the variables of {% for a, b in x %} "[object Object]" for the included templates; this gives them their names
nunjucks.nodes.Symbol.prototype.toString = function name() { return this.value; };

// Python: an empty list, dictionary or text is false. The conditions of the templates are compiled with this rule.
nunjucks.runtime.pyTruth = (v) => {
  if (v instanceof Number) return v.valueOf() !== 0;
  if (Array.isArray(v)) return v.length > 0;
  if (v && typeof v === 'object' && v.constructor === Object) return Object.keys(v).length > 0;
  return !!v;
};
const compiler = nunjucks.compiler.Compiler.prototype;
for (const kind of ['compileIf', 'compileInlineIf', 'compileNot']) {
  const field = kind === 'compileNot' ? 'target' : 'cond';
  const original = compiler[kind];
  compiler[kind] = function compileWithTruth(node, frame, ...rest) {
    const inner = node[field];
    const { compile } = this;
    this.compile = function compileOnce(n, f) {
      if (n !== inner) return compile.call(this, n, f);
      this._emit('runtime.pyTruth(');
      compile.call(this, n, f);
      this._emit(')');
      return undefined;
    };
    try { return original.call(this, node, frame, ...rest); } finally { this.compile = compile; }
  };
}

const pad = (n, w = 2) => String(n).padStart(w, '0');

/** A date with Python's strftime (times are the server's UTC times, as the website prints them). */
class PyDate {
  constructor(iso) { this.iso = String(iso).replace('Z', ''); this.d = new Date(`${this.iso}Z`); }
  strftime(f) {
    const d = this.d;
    const map = { d: pad(d.getUTCDate()), m: pad(d.getUTCMonth() + 1), Y: d.getUTCFullYear(), y: pad(d.getUTCFullYear() % 100), H: pad(d.getUTCHours()), M: pad(d.getUTCMinutes()), S: pad(d.getUTCSeconds()) };
    return f.replace(/%([a-zA-Z])/g, (all, k) => { if (!(k in map)) throw new Error(`strftime %${k}`); return map[k]; });
  }
  toString() { return this.iso.replace('T', ' '); }
}

/** A decimal that prints like Python: 100.0, not 100. */
class PyFloat extends Number {
  toString() { const v = this.valueOf(); return Number.isInteger(v) ? `${v}.0` : String(v); }
}

/** Turns the server's {'$date'} / {'$float'} tags into values the templates can print. */
function revive(v) {
  if (Array.isArray(v)) return v.map(revive);
  if (v && typeof v === 'object' && v.constructor === Object) {
    if ('$float' in v) return new PyFloat(v.$float);
    if ('$date' in v) return new PyDate(v.$date);
    return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, revive(x)]));
  }
  return v;
}

/** Flask's |tojson: sorted keys, ASCII only, safe inside <script> and attributes. */
function tojson(v) {
  const dump = (x) => {
    if (x === undefined || x === null) return 'null';
    if (x instanceof Number) return x.toString();
    if (Array.isArray(x)) return `[${x.map(dump).join(', ')}]`;
    if (typeof x === 'object') return `{${Object.keys(x).filter((k) => x[k] !== undefined).sort().map((k) => `${dump(k)}: ${dump(x[k])}`).join(', ')}}`;
    return JSON.stringify(x);
  };
  return dump(v).replace(/[\u007f-\uffff]/g, (c) => `\\u${c.charCodeAt(0).toString(16).padStart(4, '0')}`)
    .replace(/</g, '\\u003c').replace(/>/g, '\\u003e').replace(/&/g, '\\u0026').replace(/'/g, '\\u0027');
}

/** Python's '%02d' % x and '%g' % x, the forms the templates use. */
function format(f, ...args) {
  return String(f).replace(/%(0?)(\d*)([dgs])/g, (all, zero, w, kind) => {
    const v = args.shift();
    const s = kind === 'd' ? String(Math.trunc(v)) : kind === 'g' ? String(Number(Number(v).toPrecision(6))) : String(v);
    return w ? s.padStart(Number(w), zero ? '0' : ' ') : s;
  });
}

const attr = (o, name) => String(name).split('.').reduce((x, k) => (x === undefined || x === null ? undefined : x[k]), o);
const tests = { equalto: (a, b) => a === b, '==': (a, b) => a === b };
const matches = (item, name, test, arg) => { const v = attr(item, name); if (test === undefined) return !!v; if (!tests[test]) throw new Error(`test ${test}`); return tests[test](v, arg); };

/** Python tuples of a tag, ('a', 'b'), as lists: a bracket that is not a call and has a comma of its own. */
function tuples(tag) {
  const out = [...tag], open = [];
  let quote = '';
  for (let i = 0; i < tag.length; i++) {
    const c = tag[i];
    if (quote) { if (c === '\\') i += 1; else if (c === quote) quote = ''; } else if (c === "'" || c === '"') quote = c;
    else if ('([{'.includes(c)) open.push({ at: i, tuple: c === '(' && !/[\w)\]]$/.test(tag.slice(0, i)), comma: false });
    else if (c === ',' && open.length) open[open.length - 1].comma = true;
    else if (')]}'.includes(c) && open.length) { const o = open.pop(); if (o.tuple && o.comma) { out[o.at] = '['; out[i] = ']'; } }
  }
  return out.join('');
}

/** Jinja syntax nunjucks does not read (or reads differently): {% with %}, tuples, text[:45], {% for x in y if x.a == 'b' %}. */
function adapt(src) {
  return src
    .replace(/\{%-?\s*with\s+([\s\S]*?)%\}/g, '{% set $1%}').replace(/\{%-?\s*endwith\s*-?%\}/g, '')
    .replace(/\{%[\s\S]*?%\}/g, tuples)
    .replace(/\b([a-zA-Z_][\w.]*)\[:(\d+)\]/g, '($1|first_n($2))')
    .replace(/\{% for (\w+) in ([\w.]+) if \1\.(\w+) == ('[^']*') %\}/g, "{% for $1 in $2|selectattr('$3', 'equalto', $4) %}");
}

class Loader extends nunjucks.Loader {
  constructor(dir) { super(); this.dir = dir; }
  getSource(name) {
    const full = path.resolve(this.dir, name);
    if (!full.startsWith(path.resolve(this.dir) + path.sep)) throw new Error('bad_template');
    return { src: adapt(fs.readFileSync(full, 'utf8').replace(/\r?\n$/, '')), path: full, noCache: false };
  }
}

/** {{ url_for('endpoint', id=5, v=2) }} from the server's own list of addresses. */
function makeUrlFor(urls, staticUrl) {
  return (endpoint, kw = {}) => {
    const args = { ...kw };
    delete args.__keywords;
    if (endpoint === 'static') return `/static/${args.filename}`;
    if (!urls[endpoint]) throw new Error(`url_for ${endpoint}`);
    const p = urls[endpoint].replace(/<(?:\w+:)?(\w+)>/g, (all, k) => { const v = args[k]; delete args[k]; return encodeURIComponent(v); });
    const rest = Object.entries(args).filter(([, v]) => v !== undefined && v !== null);
    return p + (rest.length ? `?${new URLSearchParams(rest).toString()}` : '');
  };
}

/**
 * ctx = the server's page data, versions = {'css/base.css': mtime}. Returns render(name, vars, request).
 */
function createRenderer({ dir, ctx, versions }) {
  const env = new nunjucks.Environment(new Loader(dir), { autoescape: true, throwOnUndefined: false });
  const { SafeString } = nunjucks.runtime;
  const safe = (s) => new SafeString(s);
  env.addFilter('tojson', (v) => safe(tojson(v)));
  env.addFilter('format', format);
  env.addFilter('selectattr', (list, ...a) => (list || []).filter((x) => matches(x, ...a)));
  env.addFilter('rejectattr', (list, ...a) => (list || []).filter((x) => !matches(x, ...a)));
  env.addFilter('first_n', (x, n) => x.slice(0, n));
  env.addFilter('sum', (list, kw) => list.reduce((n, x) => n + Number(kw && kw.attribute ? attr(x, kw.attribute) : x), 0));
  env.addFilter('round', (x) => { const n = Number(x), f = Math.floor(n); return n - f === 0.5 ? (f % 2 === 0 ? f : f + 1) : Math.round(n); });
  env.addFilter('int', (x) => Math.trunc(Number(x)));
  env.addTest('false', (v) => v === false);
  env.addTest('true', (v) => v === true);
  const g = revive(ctx.globals);
  return function render(name, vars, request) {
    const lang = request.lang;
    const texts = lang === 'bg' ? ctx.texts : {};
    const globals = {              // set on the environment: imported macros see only globals, as in Jinja
      ...g,
      user_pref_theme: request.theme || g.user_pref_theme,
      registrations_paused: () => g.registrations_paused,
      administration_codes: () => g.administration_codes,
      upgrade_ad_plans: () => [],
      just_logged_in: false,
      _: (text) => (Object.prototype.hasOwnProperty.call(texts, text) ? texts[text] : text),
      ui_lang: () => lang,
      i18n_js: () => (lang === 'bg' ? ctx.js_texts : {}),
      url_for: makeUrlFor(ctx.urls),
      static_url: (f) => `/static/${f}?v=${versions[f] || 0}`,
      get_flashed_messages: () => request.flashes || [],
      config: g.config,                       // .get(key, default) of a plain object comes from installJinjaCompat
      session: { user_id: ctx.user.id },
      request: { endpoint: request.endpoint, cookies: { ...request.cookies } },
    };
    for (const [k, v] of Object.entries(globals)) env.addGlobal(k, v);
    return env.render(name, vars);
  };
}

module.exports = { createRenderer, revive, tojson, format, PyDate, PyFloat, adapt };
