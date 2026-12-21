// app/static/js/library-tonnage.js
// Library steps: Maritime -> tonnage (500 GT or more / Up to 500 GT) -> Deck / Engine.
// Shared by the library (library.js asks libTestsFor() / libTonnageLabel()) and the free demo page (demo.js uses libTonnageMatches()).
var libTonnage = null;
var LIB_TONNAGE_LABELS = { over_500: '500 GT or more', up_to_500: 'Up to 500 GT' };

// Navigation areas of the Deck department of a country that has them (US, services/administration.py AREA_ADMINISTRATIONS).
var libArea = null;
var LIB_AREA_LABELS = { oceans_near_coastal: 'Oceans or Near Coastal', great_lakes_inland: 'Great Lakes and Inland', river: 'River',
                        additional: 'Additional', towing_vessel: 'Towing Vessel', modu: 'MODU' };
var libDeptAction = null;       // the page's function that opens a department (showDept in the library, showDemoDept in the demo)

function libHasAreas() {
  var f = document.getElementById('libFlow');
  return !!(f && f.dataset.areas);
}

// The line under the department title: the tonnage, or (countries without tonnage) the chosen navigation area.
function libTonnageLabel() { return libTonnage ? LIB_TONNAGE_LABELS[libTonnage] : (libArea ? LIB_AREA_LABELS[libArea] : ''); }

// Tests of the chosen tonnage for one department and level.
function libTonnageMatches(t) { return libNoTonnage() || t.tonnage === libTonnage; }

// The country of the flag has no tonnage (US, services/administration.py): no tonnage step, every test of the flag is shown.
function libNoTonnage() {
  var f = document.getElementById('libFlow');
  return !!(f && f.dataset.noTonnage);
}

function libTestsFor(cat, levelKey) {
  return TESTS.filter(function (t) { return t.category === cat && t.level_key === levelKey && libTonnageMatches(t); });
}

// Tests of a position. A US position (an exam, r.code) shows every module that is part of it, whatever its level; a module is part of
// many exams (t.exam_codes), so it appears under all of them. A test with no exams assigned yet is shown under every position, never
// hidden silently. The same module uploaded for two levels is one card.
function libTestsForRank(cat, r, list) {          // list: the page's tests (the demo passes its own), default TESTS of the library
  if (!r.code) return libTestsFor(cat, r.level);
  var seen = {};
  return (list || TESTS).filter(function (t) {
    if (t.category !== cat || !libTonnageMatches(t)) return false;
    var codes = t.exam_codes || [];
    if (codes.length && codes.indexOf(r.code) < 0) return false;
    if (seen[t.title]) return false;
    seen[t.title] = true;
    return true;
  });
}

// The area whose positions contain one of the test's exams (opening a test found by the search), else null.
function libAreaOfTest(t) {
  var areas = libUsDeck();
  var codes = t.exam_codes || [];
  return Object.keys(areas).find(function (a) { return areas[a].some(function (p) { return codes.indexOf(p.code) >= 0; }); }) || null;
}

// Back at the top of the page: the back arrow then sits at the same screen height in every step and department view.
function libScrollTop() {
  window.scrollTo(0, 0);
  var sc = document.querySelector('.lib-scroll');
  if (sc) sc.scrollTop = 0;
}

// Phones: a step that just opened (tonnage choice, then the Deck / Engine choice under it) is scrolled up under the header, so the choice
// below the one just made is not left half hidden at the bottom of the screen. Not used while a search jumps straight to a test.
var libRevealOff = false;
function libReveal(id) {
  if (libRevealOff || !window.matchMedia('(max-width: 767px)').matches) return;
  setTimeout(function () {
    var el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, 560);                                    // after the step's open animation (.5s) has made room, else the page is still too short to scroll
}

// The flag carousel above the search row follows the steps: all flags (before Maritime) -> only the chosen flag (Maritime pressed) ->
// gone (a department is open, so only the search row is left at the top). The animation is CSS (css/dept-country.css, .is-solo / .is-gone).
function libFlagsMode(mode) {
  var nav = document.getElementById('libFlags');
  if (nav) {
    nav.classList.toggle('is-solo', mode === 'solo' || mode === 'gone');
    nav.classList.toggle('is-gone', mode === 'gone');
  }
  var hero = document.querySelector('.demo-hero');           // the demo's "Try free demo" title folds away together with the flags
  if (hero) hero.classList.toggle('is-gone', mode === 'gone');
}

// The mode the flags should have while the Maritime flow is on screen: folded (only the search row on top) once the areas (US) or a
// tonnage (BG) were chosen, so the Deck / Engine cards (or the areas) come up under the search row; else only the chosen flag.
function libFlowFlagsMode() {
  var areaOpen = document.getElementById('areaStep').classList.contains('lib-step-open');
  var tonnageChosen = !libNoTonnage() && !!libTonnage;
  return areaOpen || tonnageChosen ? 'gone' : 'solo';
}

// A department opens (library showDept and demo showDemoDept): the Maritime flow and the flags make room for its positions.
function libEnterDept() {
  document.getElementById('libFlow').style.display = 'none';
  libFlagsMode('gone');
  libScrollTop();
}

function libStepOpen(id, open) {
  var el = document.getElementById(id);
  if (el) el.classList.toggle('lib-step-open', open);
}

function showTonnages() {
  var m = document.getElementById('maritimeStep');
  m.classList.remove('lib-step-open');
  m.classList.add('lib-step-closed');
  libStepOpen('libBackStep', true);
  libFlagsMode('solo');
  if (libNoTonnage()) { libStepOpen('deptSelect', true); libReveal('deptSelect'); return; }     // straight to Deck / Engine
  libStepOpen('tonnageStep', true);
  libReveal('tonnageStep');
}

// Deck / Engine card: the Deck of a country with areas first opens the areas; everything else opens the department directly.
function libChooseDept(action, dept) {
  libDeptAction = action;
  libArea = null;
  libStepOpen('areaStep', false);
  if (dept === 'deck' && libHasAreas()) {
    libStepOpen('deptSelect', false);                 // the Deck / Engine cards give way to the areas
    libFlagsMode('gone');                             // and the flags (and the demo title) fold away: only the search row stays on top
    libStepOpen('areaStep', true);
    libScrollTop();                                   // the search row stays in view above the areas (no scroll-under-header here)
    return;
  }
  window[action](dept);
}

function libPickArea(key) {
  libArea = key;
  window[libDeptAction]('deck');
}

// One step back: department view -> Maritime flow; areas -> Deck / Engine choice; department choice -> tonnage choice -> Maritime.
function libBack() {
  // inside Deck / Engine: back to the Maritime flow exactly as it was left (the arrow itself never moves)
  var open = ['deckDept', 'engineDept'].some(function (id) {
    var d = document.getElementById(id);
    return d && d.style.display === 'block';
  });
  if (open) { libBackFromDept(); return; }
  if (document.getElementById('areaStep').classList.contains('lib-step-open')) {
    libStepOpen('areaStep', false);
    libStepOpen('deptSelect', true);                  // back to the Deck / Engine cards
    libFlagsMode('solo');
    libArea = null;
    return;
  }
  if (document.getElementById('deptSelect').classList.contains('lib-step-open')) {
    libStepOpen('deptSelect', false);
    if (libNoTonnage()) { libShowMaritime(); return; }
    libTonnage = null;
    libFlagsMode('solo');                             // the flag and the title come back (only the chosen flag, as after Maritime)
    Object.keys(LIB_TONNAGE_LABELS).forEach(function (k) {
      document.getElementById('tonCard-' + k).classList.remove('is-chosen', 'is-faded');
    });
    return;
  }
  libStepOpen('tonnageStep', false);
  libShowMaritime();
}

function libShowMaritime() {
  libStepOpen('libBackStep', false);
  libFlagsMode('all');
  var m = document.getElementById('maritimeStep');
  m.classList.remove('lib-step-closed');
  m.classList.add('lib-step-open');
}

// From a department's tests back to the Maritime flow, exactly as it was left.
function libBackFromDept() {
  var sr = document.getElementById('searchResults');
  if (sr) { sr.style.display = 'none'; sr.innerHTML = ''; }
  hideDept();
  libFlagsMode(libFlowFlagsMode());
  libScrollTop();
}

function selectTonnage(key) {
  libTonnage = key;
  Object.keys(LIB_TONNAGE_LABELS).forEach(function (k) {
    var c = document.getElementById('tonCard-' + k);
    c.classList.toggle('is-chosen', k === key);
    c.classList.toggle('is-faded', k !== key);
  });
  libStepOpen('deptSelect', true);
  libFlagsMode('gone');                               // the flag and the demo title fold away, as in the US flow
  libScrollTop();                                     // the search row stays in view above the cards
}

// Search jumps straight to a test: show the flow state of that test's tonnage.
function libSetTonnage(key) { libRevealOff = true; showTonnages(); if (!libNoTonnage()) selectTonnage(key); libRevealOff = false; }

// Shared by the library cards and the demo cards: HTML-escape a title, and expand/collapse a one-line (ellipsis) title on click.
function libEsc(v){ return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;'); }
function toggleLibTitle(el){ el.classList.toggle('is-expanded'); }
