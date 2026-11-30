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

// One step back: department choice -> tonnage choice -> Maritime.
function libBack() {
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
