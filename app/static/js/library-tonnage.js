// app/static/js/library-tonnage.js
// Library steps: Maritime -> tonnage (500 GT or more / Up to 500 GT) -> Deck / Engine.
// Shared by the library (library.js asks libTestsFor() / libTonnageLabel()) and the free demo page (demo.js uses libTonnageMatches()).
var libTonnage = null;
var LIB_TONNAGE_LABELS = { over_500: '500 GT or more', up_to_500: 'Up to 500 GT' };

function libTonnageLabel() { return libTonnage ? LIB_TONNAGE_LABELS[libTonnage] : ''; }

// Tests of the chosen tonnage for one department and level.
function libTonnageMatches(t) { return t.tonnage === libTonnage; }

function libTestsFor(cat, levelKey) {
  return TESTS.filter(function (t) { return t.category === cat && t.level_key === levelKey && libTonnageMatches(t); });
}

// Back at the top of the page: the back arrow then sits at the same screen height in every step and department view.
function libScrollTop() {
  window.scrollTo(0, 0);
  var sc = document.querySelector('.lib-scroll');
  if (sc) sc.scrollTop = 0;
}

function libStepOpen(id, open) {
  var el = document.getElementById(id);
  if (el) el.classList.toggle('lib-step-open', open);
}

function showTonnages() {
  var m = document.getElementById('maritimeStep');
  m.classList.remove('lib-step-open');
  m.classList.add('lib-step-closed');
  libStepOpen('tonnageStep', true);
  libStepOpen('libBackStep', true);
}

// One step back: department view -> Maritime flow; department choice -> tonnage choice -> Maritime.
function libBack() {
  // inside Deck / Engine: back to the Maritime flow exactly as it was left (the arrow itself never moves)
  var open = ['deckDept', 'engineDept'].some(function (id) {
    var d = document.getElementById(id);
    return d && d.style.display === 'block';
  });
  if (open) { libBackFromDept(); return; }
  if (document.getElementById('deptSelect').classList.contains('lib-step-open')) {
    libStepOpen('deptSelect', false);
    libTonnage = null;
    Object.keys(LIB_TONNAGE_LABELS).forEach(function (k) {
      document.getElementById('tonCard-' + k).classList.remove('is-chosen', 'is-faded');
    });
    return;
  }
  libStepOpen('tonnageStep', false);
  libStepOpen('libBackStep', false);
  var m = document.getElementById('maritimeStep');
  m.classList.remove('lib-step-closed');
  m.classList.add('lib-step-open');
}

// From a department's tests back to the Maritime flow, exactly as it was left.
function libBackFromDept() {
  var sr = document.getElementById('searchResults');
  if (sr) { sr.style.display = 'none'; sr.innerHTML = ''; }
  hideDept();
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
}

// Search jumps straight to a test: show the flow state of that test's tonnage.
function libSetTonnage(key) { showTonnages(); selectTonnage(key); }

// Shared by the library cards and the demo cards: HTML-escape a title, and expand/collapse a one-line (ellipsis) title on click.
function libEsc(v){ return String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;'); }
function toggleLibTitle(el){ el.classList.toggle('is-expanded'); }
