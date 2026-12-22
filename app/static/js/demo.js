// app/static/js/demo.js
// Demo page — извлечена от app/templates/demo.html (Правило 1+2).
// Очаква window.DEMO_DATA = {tests}

var demoTests = window.DEMO_DATA.tests;
const RANKS = [
  {id:'master',bg:'Captain / Master',en:'Captain',level:'Management Level',stripes:4,tests:[{t:'Bridge Management',s:'Management · 60 questions',demo:true},{t:'Advanced Stability',s:'Management · 45 questions'},{t:'Maritime Law & Conventions',s:'Management · 50 questions'}]},
  {id:'chief',bg:'Chief Officer',en:'Chief Officer',level:'Management Level',stripes:3,tests:[{t:'Cargo Operations',s:'Management · 55 questions',demo:true},{t:'Ship Stability',s:'Management · 50 questions'}]},
  {id:'second',bg:'Second Officer',en:'Second Officer',level:'Operational Level',stripes:2,tests:[{t:'Navigation — COLREG',s:'Operational · 60 questions',demo:true},{t:'Chart Work & ECDIS',s:'Operational · 45 questions'}]},
  {id:'third',bg:'Third Officer',en:'Third Officer',level:'Operational Level',stripes:1,tests:[{t:'Basic Navigation',s:'Operational · 50 questions',demo:true},{t:'Firefighting & LSA',s:'Operational · 40 questions'}]},
  {id:'cadet',bg:'Deck Cadet',en:'Deck Cadet',level:'Academy Level',stripes:0,tests:[{t:'Introduction to Navigation',s:'Academy · 40 questions',demo:true},{t:'Seamanship Basics',s:'Academy · 35 questions'}]},
];

const ENGINE_RANKS = [
  {id:'chiefeng',bg:'Chief Engineer',en:'Chief Engineer',level:'Management Level',stripes:4,tests:[{t:'Engine Room Management',s:'Management · 60 questions',demo:true},{t:'Marine Diesel Engines',s:'Management · 45 questions'},{t:'Maritime Law & Conventions',s:'Management · 50 questions'}]},
  {id:'secondeng',bg:'Second Engineer',en:'Second Engineer',level:'Management Level',stripes:3,tests:[{t:'Auxiliary Machinery',s:'Management · 55 questions',demo:true},{t:'Engine Operations',s:'Management · 50 questions'}]},
  {id:'electrical',bg:'ETO',en:'Electrical Officer',level:'',stripes:3,tests:[{t:'Marine Electrical Systems',s:'Management · 55 questions',demo:true},{t:'Automation & Control Systems',s:'Management · 45 questions'}]},
  {id:'thirdeng',bg:'Third Engineer',en:'Third Engineer',level:'Operational Level',stripes:2,tests:[{t:'Marine Electrotechnology',s:'Operational · 60 questions',demo:true},{t:'Pumps & Piping Systems',s:'Operational · 45 questions'}]},
  {id:'fourtheng',bg:'Fourth Engineer',en:'Fourth Engineer',level:'Operational Level',stripes:1,tests:[{t:'Basic Engineering',s:'Operational · 50 questions',demo:true},{t:'Firefighting & LSA',s:'Operational · 40 questions'}]},
  {id:'enginecadet',bg:'Engine Cadet',en:'Engine Cadet',level:'Academy Level',stripes:0,tests:[{t:'Introduction to Marine Engineering',s:'Academy · 40 questions',demo:true},{t:'Engineering Basics',s:'Academy · 35 questions'}]},
];

// The positions of the flag's country (library-ranks.js) in the demo card shape; the Bulgarian lists above are used for every other flag.
function demoRanks(kind, bgList) {
  var list = libRanks(kind, null);
  if (!list) return bgList;
  return list.map(function (r) {
    rankLevelMap[r.id] = r.level;
    rankCodeMap[r.id] = r.code || null;
    if (r.code) return {id: r.id, bg: r.label, en: r.code, level: '', stripes: r.stripes, tests: []};     // US position: the exam code under the title
    return {id: r.id, bg: r.label, en: r.label, level: r.level === 'management' ? 'Management Level' : 'Operational Level', stripes: r.stripes, tests: []};
  });
}

const openRanks = {};
const rankLevelMap = {master:'management',chief:'management',second:'operational',third:'operational',cadet:'operational',chiefeng:'management',secondeng:'management',electrical:'eto',thirdeng:'operational',fourtheng:'operational',enginecadet:'operational'};

const rankCodeMap = {};      // US positions: rank id -> exam code

function getRealTests(rankId, category) {
  category = category || 'deck';
  if (rankCodeMap[rankId]) return libTestsForRank(category, {code: rankCodeMap[rankId]}, demoTests);
  const levelKey = rankLevelMap[rankId] || 'operational';
  return demoTests.filter(t => t.category === category && t.level_key === levelKey && libTonnageMatches(t));
}

function renderTestCard(tst) {
  return `<div id="demo-test-${tst.id}" style="background:rgba(232,160,32,0.08);border:1.5px solid rgba(232,160,32,0.45);border-radius:12px;padding:14px 16px;display:flex;justify-content:space-between;align-items:center">
      <div class="demo-test-info">
        <div class="demo-test-title" title="${libEsc(tst.title)}" data-on-click='[["toggleLibTitle","$this"]]'>${libEsc(tst.title)}</div>
        <div style="font-size:11px;color:rgba(232,237,242,0.5);margin-top:3px">${tst.question_count} ${t('questions')}</div>
      </div>
      <div style="position:relative;flex-shrink:0;overflow:visible">
        <button type="button" data-on-click='[["!stop"],["toggleDD","$this"]]' style="background:#e8a020;color:#071a2e;border:none;border-radius:8px;padding:7px 14px;font-size:11px;font-weight:600;cursor:pointer;white-space:nowrap;width:96px;box-sizing:border-box;display:inline-flex;align-items:center;justify-content:center;gap:4px;min-height:36px">
          ${t('Load')} <span style="font-size:9px;display:inline-block;transition:transform 0.2s">▾</span>
        </button>
        <div class="ddm" style="display:none;position:absolute;right:0;top:calc(100% + 6px);z-index:9999;overscroll-behavior:contain;background:rgba(10,24,47,0.98);border:1px solid rgba(232,160,32,0.3);border-radius:12px;min-width:225px;box-shadow:0 20px 60px rgba(0,0,0,0.85)">
          <div style="padding:8px 14px 6px;border-bottom:1px solid rgba(255,255,255,0.06)"><p style="font-size:9px;color:rgba(232,160,32,0.75);font-weight:700;letter-spacing:0.1em;text-transform:uppercase;margin:0">${t('Choose Mode')}</p></div>
          <a href="/demo/test/${tst.id}?mode=test" class="dml"><span class="dmi">📝</span><div><p class="dmt">${t('Test')}</p><p class="dms">${t('All questions in order')}</p></div></a>
          <a href="/demo/test/${tst.id}?mode=mix" class="dml"><span class="dmi">🔀</span><div><p class="dmt">${t('Mix')}</p><p class="dms">${t('Questions shuffled')}</p></div></a>
          <div class="dml" style="opacity:0.35;cursor:pointer" data-on-click='[["showDemoMistakesNotice"]]'><span class="dmi">❌</span><div><p class="dmt">${t('Mistakes')}</p><p class="dms">${t('Not available in the demo')}</p></div></div>
          <a href="/demo/test/${tst.id}?mode=simulator" class="dml" style="border-bottom:none"><span class="dmi">🎯</span><div><p class="dmt">${t('Simulator')}</p><p class="dms">${tSimLabel(tst.simulator_label)}</p></div></a>
        </div>
      </div>
    </div>`;
}

// ERROR/Mistakes: тези данни се трупат с времето в акаунта — в демото няма какво да се покаже
function showDemoMistakesNotice() {
  var old = document.getElementById('demoMistakesNotice');
  if (old) old.remove();
  var el = document.createElement('div');
  el.id = 'demoMistakesNotice';
  el.textContent = t('Mistakes build up as you solve tests, so they cannot be tried in the demo at this stage.');
  el.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:100000;background:#0d1f35;color:#fff;border:1px solid rgba(232,160,32,0.45);border-radius:12px;padding:12px 18px;font-size:13px;line-height:1.5;max-width:min(92vw,420px);box-shadow:0 20px 60px rgba(0,0,0,0.6)';
  document.body.appendChild(el);
  setTimeout(function(){ if (el.parentNode) el.remove(); }, 5000);
}

function renderDeckRanks(){
  document.getElementById('deckRanks').innerHTML = demoRanks('deck', RANKS).map((r,i)=>{
    const realTests = getRealTests(r.id, 'deck');
    const hasReal = realTests.length > 0;
    return `<div class="rank-card ${openRanks[r.id]?'open':''}" id="card-${r.id}" style="animation:fadeIn 0.35s ${i*60}ms ease both">
      <div class="rank-header" data-on-click='[["toggleRank","${r.id}"]]'>
        <div style="display:flex;align-items:center;gap:14px">
          <div class="epaulette">${stripes(r.stripes)}</div>
          <div>
            <div class="rank-title">${r.bg}</div>
            <div style="font-size:11px;color:rgba(232,237,242,0.4);margin-top:2px">${r.en}${r.level?' · '+r.level:''}</div>
          </div>
        </div>
        <div class="chevron">▾</div>
      </div>
      <div class="rank-body">
        <div class="rank-inner">
          ${hasReal?`<div style="margin-bottom:14px"><div style="font-size:11px;color:#e8a020;font-weight:600;margin-bottom:8px;display:flex;align-items:center;gap:6px"><span style="width:5px;height:5px;border-radius:50%;background:#e8a020;display:inline-block"></span>${t('Available tests')}</div><div style="display:flex;flex-direction:column;gap:8px">${realTests.map(t=>renderTestCard(t)).join('')}</div></div>`:'<div style="text-align:center;padding:24px;color:rgba(232,237,242,0.3);font-size:13px"><i class="fa-solid fa-lock" style="font-size:24px;margin-bottom:8px;display:block;opacity:0.3"></i>' + t('Tests coming soon') + '</div>'}
        </div>
      </div>
    </div>`;
  }).join('');
  renderRatings('deck');          // подзаглавието на Ratings се показва веднага, не само след отваряне
}

function renderEngineRanks(){
  document.getElementById('engineRanks').innerHTML = demoRanks('engine', ENGINE_RANKS).map((r,i)=>{
    const realTests = getRealTests(r.id, 'engine');
    const hasReal = realTests.length > 0;
    return `<div class="rank-card ${openRanks[r.id]?'open':''}" id="card-${r.id}" style="animation:fadeIn 0.35s ${i*60}ms ease both">
      <div class="rank-header" data-on-click='[["toggleRank","${r.id}"]]'>
        <div style="display:flex;align-items:center;gap:14px">
          <div class="epaulette">${stripes(r.stripes)}</div>
          <div>
            <div class="rank-title">${r.bg}</div>
            <div style="font-size:11px;color:rgba(232,237,242,0.4);margin-top:2px">${r.en}${r.level?' · '+r.level:''}</div>
          </div>
        </div>
        <div class="chevron">▾</div>
      </div>
      <div class="rank-body">
        <div class="rank-inner">
          ${hasReal?`<div style="margin-bottom:14px"><div style="font-size:11px;color:#e8a020;font-weight:600;margin-bottom:8px;display:flex;align-items:center;gap:6px"><span style="width:5px;height:5px;border-radius:50%;background:#e8a020;display:inline-block"></span>${t('Available tests')}</div><div style="display:flex;flex-direction:column;gap:8px">${realTests.map(t=>renderTestCard(t)).join('')}</div></div>`:'<div style="text-align:center;padding:24px;color:rgba(232,237,242,0.3);font-size:13px"><i class="fa-solid fa-lock" style="font-size:24px;margin-bottom:8px;display:block;opacity:0.3"></i>' + t('Tests coming soon') + '</div>'}
        </div>
      </div>
    </div>`;
  }).join('');
  renderRatings('engine');
}

function toggleRank(id){
  openRanks[id] = !openRanks[id];
  renderDeckRanks();
  renderEngineRanks();
}

function renderRatings(cat) {
  const tests = demoTests.filter(t => t.category === cat && t.level_key === 'support' && libTonnageMatches(t));
  const innerId  = cat === 'deck' ? 'deckRatingsInner'  : 'engineRatingsInner';
  const subId    = cat === 'deck' ? 'deckRatingsSub'    : 'engineRatingsSub';
  const countrySub = libRanks(cat === 'deck' ? 'deckRatings' : 'engineRatings', null);
  const subTxt   = countrySub ? countrySub[0].label
                 : cat === 'deck' ? 'Bosun · Able Seaman · Ordinary Seaman'
                                  : 'Motorman · Oiler · Wiper';
  const subEl = document.getElementById(subId);
  if (subEl) subEl.textContent = subTxt;
  const el = document.getElementById(innerId);
  if (!el) return;
  if (!tests.length) {
    el.innerHTML = '<div style="text-align:center;padding:24px;color:rgba(232,237,242,0.3);font-size:13px"><i class="fa-solid fa-lock" style="font-size:24px;margin-bottom:8px;display:block;opacity:0.3"></i>' + t('Ratings tests coming soon') + '</div>';
    return;
  }
  el.innerHTML = '<div style="display:flex;flex-direction:column;gap:8px">' +
    tests.map(t => renderTestCard(t)).join('') + '</div>';
}

function toggleRatings(){
  const card = document.getElementById('ratingsCard');
  card.classList.toggle('open');
  if (card.classList.contains('open')) renderRatings('deck');
}

function toggleEngineRatings(){
  const card = document.getElementById('engineRatingsCard');
  card.classList.toggle('open');
  if (card.classList.contains('open')) renderRatings('engine');
}

function showDemoDept(dept){
  libEnterDept();      // hides the Maritime / tonnage / department steps and the flags
  if(dept==='deck'){
    document.getElementById('deckDept').style.display = 'block';
    renderDeckRanks();
  } else {
    document.getElementById('engineDept').style.display = 'block';
    renderEngineRanks();
  }
}

function filterDemoTests(q){
  var el = document.getElementById('searchResults');
  if(!q || q.length < 2){ el.style.display='none'; return; }
  var found = demoTests.filter(t => t.title.toLowerCase().includes(q.toLowerCase()));
  el.style.display = 'block';
  el.innerHTML = found.length ? '<div style="display:flex;flex-direction:column;gap:8px">' + found.map(renderTestCard).join('') + '</div>'
    : '<p style="color:rgba(232,237,242,0.4);font-size:14px">' + t('No tests found') + '</p>';
}

var _demoDD = null, _demoDDOrigin = null, _demoDDArrow = null;

function closeDemoDD() {
  if (_demoDDArrow) _demoDDArrow.style.transform = '';
  _demoDDArrow = null;
  if (_demoDD) { if (_demoDDOrigin) _demoDDOrigin.appendChild(_demoDD); resetDropdown(_demoDD); }
  _demoDD = null; _demoDDOrigin = null;
}

function toggleDD(btn) {
  var dd = btn.nextElementSibling;
  var arrow = btn.querySelector('span');
  var wasOpen = (dd === _demoDD);
  closeDemoDD();
  if (wasOpen || !dd) return;
  if (arrow) { arrow.style.transform = 'rotate(180deg)'; _demoDDArrow = arrow; }
  _demoDDOrigin = btn.parentElement;
  placeDropdown(dd, btn);                 // always inside the visible screen (dropdown-place.js)
  _demoDD = dd;
}

document.addEventListener('click', closeDemoDD);
window.addEventListener('resize', closeDemoDD);
window.addEventListener('scroll', function(e){ if (!(_demoDD && e.target instanceof Node && _demoDD.contains(e.target))) closeDemoDD(); }, true);   // scrolling inside the menu itself keeps it open

// Deep link from the public pages (/tests/..., /positions/...): /demo?test=<id> or /demo?category=deck&position=master&tonnage=over_500
// opens the tonnage, the department and the card of that position (the first one of the level for a test) and marks the test.
function demoDeepLink() {
  var q = new URLSearchParams(window.location.search);
  var test = null, category = q.get('category'), position = q.get('position'), tonnage = q.get('tonnage');
  if (q.get('test')) {
    test = demoTests.filter(function (t) { return String(t.id) === q.get('test'); })[0];
    if (!test) return;
    category = test.category; tonnage = test.tonnage;
    position = null;
    if (test.level_key === 'support') position = 'ratings';
    else demoRanks(category === 'engine' ? 'engine' : 'deck', category === 'engine' ? ENGINE_RANKS : RANKS).some(function (r) { if (rankLevelMap[r.id] === test.level_key) { position = r.id; return true; } });
  }
  if ((!libNoTonnage() && !LIB_TONNAGE_LABELS[tonnage]) || (category !== 'deck' && category !== 'engine') || !position) return;
  libSetTonnage(tonnage);
  showDemoDept(category);
  var cardId;
  if (position === 'ratings') {
    cardId = category === 'engine' ? 'engineRatingsCard' : 'ratingsCard';
    if (category === 'engine') toggleEngineRatings(); else toggleRatings();
  } else {
    openRanks[position] = true;
    renderDeckRanks(); renderEngineRanks();
    cardId = 'card-' + position;
  }
  var card = document.getElementById(cardId);
  if (!card) return;
  card.scrollIntoView({ block: 'start' });
  var mark = test && document.getElementById('demo-test-' + test.id);
  if (mark) mark.classList.add('is-target');
}
document.addEventListener('DOMContentLoaded', demoDeepLink);   // after common.js (stripes, hideDept) is loaded
