// Test id awaiting confirmation in the "select this test" popup
var pendingId = null;

// Library страница - извлечена логика (виж app/templates/user/library.html за данните)
function closeAwaitingTestPopup() {
  document.getElementById('awaitingTestOverlay').classList.remove('show');
}
// Popup-ът "Избери тест сега" беше премахнат по изрично желание - потребителят
// иска директен достъп до библиотеката, без прекъсващи съобщения, дори когато
// LIB.needs_first_selection е true.
// Ако потребителят е по средата на Gold активация (избрал е 1-ви тест,
// после е презаредил страницата преди да завърши) - показваме отново
// popup-а за 2-ри тест автоматично, вместо да го изгубим тихо.
// При bfcache restore (браузърът показва мигновено ПОСЛЕДНИЯ DOM snapshot
// на страницата, вкл. отворени overlay-и, докато чака fresh reload) -
// потребителят виждаше 'Higher plan needed' попъпа да "проблясва" за момент
// при връщане назад от плановата страница. Скриваме ги веднага - огледално
// на вече установения pattern в base.js за login/register/forgot модалите.
window.addEventListener('pageshow', function(e) {
  // Only a bfcache restore is cleaned: on a normal load this handler ran right AFTER the "1 more test" popup was opened
  // (DOMContentLoaded) and closed it again within a fraction of a second.
  if (!e.persisted) return;
  ['upgradeOverlay', 'overlay', 'goldSecondOverlay', 'confirmSelectOverlay', 'awaitingTestOverlay', 'activeTestModal', 'departmentModal'].forEach(function(id) {
    var el = document.getElementById(id);
    // Само нулираме inline display (не го задаваме на 'none'), защото
    // 'pageshow' се изпълнява и при НОРМАЛНО зареждане - inline
    // display:none надделяваше над .overlay.show и прозорците за избор
    // (Load/Gold/Confirm) никога не се показваха. Скриването идва от CSS
    // (.overlay {display:none}), а .show е единственото, което ги отваря.
    if (el) { el.style.display = ''; el.classList.remove('show'); }
  });
});

if (GOLD_ACTIVATION && GOLD_ACTIVATION.first_test_id) {
  document.addEventListener('DOMContentLoaded', function() {
    showGoldSecondPrompt(GOLD_ACTIVATION.first_test_title, GOLD_ACTIVATION.picks_left);
  });
}

var RANKS = [
  {id:'r1',label:'Captain / Master',stripes:4,level:'management'},
  {id:'r2',label:'Chief Officer',stripes:3,level:'management'},
  {id:'r3',label:'Second Officer',stripes:2,level:'operational'},
  {id:'r4',label:'Third Officer',stripes:1,level:'operational'},
  {id:'r5',label:'Deck Cadet',stripes:0,level:'operational'}
];
// Deck Ratings — отделна секция под основните рангове
var DECK_RATINGS = [
  {id:'dr1',label:'Bosun · Able Seaman · Ordinary Seaman',stripes:0,level:'rating_deck'}
];
var ENGINE = [
  {id:'e1',label:'Chief Engineer',stripes:4,level:'management'},
  {id:'e2',label:'Second Engineer',stripes:3,level:'management'},
  {id:'e3',label:'Third Engineer',stripes:2,level:'operational'},
  {id:'e4',label:'Fourth Engineer',stripes:1,level:'operational'},
  {id:'e5',label:'Engine Cadet',stripes:0,level:'operational'}
];
var ENGINE_RATINGS = [
  {id:'er1',label:'Oiler · Motorman · Wiper',stripes:0,level:'rating_engine'}
];

// A translated text placed inside a single-quoted argument of an inline handler string.
function libArg(text) { return String(text).replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/"/g, '&quot;'); }

function buildLibDD(tid, simLabel) {
  // The dropdown of a Free-plan card: Test / Mix / Mistakes are for paid plans (dimmed), the Simulator opens the normal simulator
  // of the selected test (1 per day); when today's simulator is already used a small inline toast explains it instead of a page that sends the user back.
  var rows = '';
  rows += '<div class="lib-dml dim"><span class="lib-dmi">📝</span><div><p class="lib-dmt">' + t('Test') + '</p><p class="lib-dms">' + t('All questions in order') + '</p></div></div>';
  rows += '<div class="lib-dml dim"><span class="lib-dmi">🔀</span><div><p class="lib-dmt">' + t('Mix') + '</p><p class="lib-dms">' + t('Questions shuffled') + '</p></div></div>';
  rows += '<div class="lib-dml dim"><span class="lib-dmi">❌</span><div><p class="lib-dmt">' + t('Mistakes') + '</p><p class="lib-dms">' + t('Only questions you got wrong') + '</p></div></div>';
  var simLimitReached = LIB.simulator_available_today === false;
  rows += simLimitReached
    ? '<div class="lib-dml lib-ddm-simulator" onclick="showLibInlineToast(event,\'' + libArg(t('Daily Limit Reached')) + '\',\'' + libArg(t('Your Free plan allows 1 simulator test per day. Please try again tomorrow.')) + '\')"><span class="lib-dmi">🎯</span><div><p class="lib-dmt">' + t('Simulator') + '</p><p class="lib-dms">'+tSimLabel(simLabel)+'</p></div></div>'
    : '<a href="/test/'+tid+'/simulator" class="lib-dml lib-ddm-simulator"><span class="lib-dmi">🎯</span><div><p class="lib-dmt">' + t('Simulator') + '</p><p class="lib-dms">'+tSimLabel(simLabel)+'</p></div></a>';

  return '<div class="ddm lib-ddm">'
    + '<div class="lib-ddm-header"><p class="lib-ddm-header-title">' + t('Choose Mode') + '</p></div>'
    + rows + '</div>';
}

// The menu of a test of the account in the Windows program: the four ways to solve, the same menu as the free demo (css/mode-menu.css).
// What cannot be opened now is dimmed and says why, so a click never leads to a page that sends the user back.
var MISTAKES_NEED_RUNS = 2;
function buildProgramDD(test) {
  var url = '/test/' + test.id, now = LIB.solve[test.id];
  var noAttempts = now.left > 0 ? '' : t('No attempts left');
  var missing = MISTAKES_NEED_RUNS - now.runs;
  var every = now.all;          // All Mistakes of this test: '' = open (services/all_mistakes.library_state); not known in an older program
  var everyWhy = !every ? '' : every === 'none' ? t('No mistakes yet') : every === 'not_included' ? t('Not included in your plan')
    : every === 'solve_1' ? t('Solve 1 more test (Test or Mix)') : t('Solve {n} more tests (Test or Mix)').replace('{n}', every.slice(6));
  var noMistakes = missing > 0 ? (missing === 1 ? t('Solve 1 more test (Test or Mix)') : t('Solve {n} more tests (Test or Mix)').replace('{n}', missing))
    : now.clean ? t('No mistakes in your last 2 tests') : '';
  return '<div class="ddm demo-ddm">' + [
    [url, 'graduation-cap', t('Test'), t('All questions in order'), noAttempts],
    [url + '?shuffle=true', 'shuffle', t('Mix'), t('Questions shuffled'), noAttempts],
    every === undefined ? [url + '/mistakes', 'circle-xmark', t('Mistakes'), t('Only questions you got wrong'), noAttempts || noMistakes]
      : [url + '/all-mistakes', 'circle-xmark', t('All Mistakes'), t('Everything you got wrong in this test'), noAttempts || everyWhy],
    [url + '/simulator', 'flag-checkered', t('Simulator'), tSimLabel(test.simulator_label), noAttempts]
  ].map(function (r) {
    var inner = '<i class="fa-solid fa-' + r[1] + ' dmi" aria-hidden="true"></i><span><span class="dmt">' + r[2] + '</span><span class="dms">' + (r[4] || r[3]) + '</span></span>';
    return r[4] ? '<div class="dml dml--off" aria-disabled="true">' + inner + '</div>' : '<a href="' + r[0] + '" class="dml">' + inner + '</a>';
  }).join('') + '</div>';
}

// The Windows program: a test of the account opens the four ways to solve; any other one is only a name.
function programCard(test, own) {
  var btn = own
    ? '<div class="lib-dd-wrap"><button onclick="event.stopPropagation();libToggleDD(this)" class="lib-btn lib-btn--load">' + t('Open') + ' <span class="lib-dd-arrow" aria-hidden="true">▾</span></button>' + buildProgramDD(test) + '</div>'
    : '<button type="button" class="lib-btn lib-btn--locked" data-on-click=\'[["openNotChosen"]]\'>' + t('Load') + '</button>';
  return '<div class="tcard ' + (own ? 'lib-card--selected' : 'lib-card--locked') + '" id="tc' + test.id + '"><div class="lib-card-info">'
    + libTitleHTML(test, !own)
    + (own ? '<div class="lib-question-count">' + libCount(test.question_count, 'question', 'questions') + '</div>' : '')
    + '</div>' + btn + '</div>';
}

// ── A plan that opens one department (LIB.door, services/department_access.py) ──
// 'open' = the test is in it, 'closed' = in the other one, 'waiting' = no test chosen yet, the first one decides; null = no such plan.
function libDoor(test) {
  if (!LIB.door) return null;
  return !LIB.door.department ? 'waiting' : LIB.door.department === test.category ? 'open' : 'closed';
}
function deptName(d) { return t(d === 'engine' ? 'Engine' : 'Deck'); }
function deptFill(text, d) { return text.replace('{dept}', deptName(d)).replace('{other}', deptName(d === 'engine' ? 'deck' : 'engine')).replace('{date}', LIB.door.until); }
function showDepartmentPopup(title, text, ask) {
  document.getElementById('departmentTitle').textContent = title;
  document.getElementById('departmentText').textContent = text;
  document.getElementById('departmentConfirm').style.display = ask ? '' : 'none';
  document.getElementById('departmentBack').textContent = t(ask ? 'Back' : 'OK');
  document.getElementById('departmentModal').classList.add('show');
}
function closeDepartmentPopup() { document.getElementById('departmentModal').classList.remove('show'); }
function openClosedDepartment(d) {
  showDepartmentPopup(deptFill(t('{dept} is closed'), d), deptFill(t('Your plan is for {dept} until {date}.'), LIB.door.department), false);
}
var departmentTest = null;
function askDepartment(id) {
  departmentTest = id;
  var d = TESTS.find(function (x) { return x.id === id; }).category;
  showDepartmentPopup(deptFill(t('Open {dept}?'), d), deptFill(t('Until {date} all tests of {dept} will be open. {other} stays closed and this cannot be changed later.'), d), true);
}
function confirmDepartment() { closeDepartmentPopup(); loadTest(departmentTest, true); }
// The test goes to the top of Home.
function loadTest(id, confirmed) {
  fetch('/library/select', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ test_id: id, confirm_department: !!confirmed }) })
    .then(function (r) { return r.json(); })
    .then(function (d) {
      if (d.success) window.location.href = DASHBOARD_URL;
      else if (d.confirm_department) askDepartment(id);
      else alert(d.message || t('Could not select the test.'));
    })
    .catch(function () { alert(t('Could not select the test.')); });
}

function openNotChosen() { document.getElementById('notChosenModal').classList.add('show'); }
function closeNotChosen() { document.getElementById('notChosenModal').classList.remove('show'); }

// Title on ONE line (ellipsis); tapping it shows the full name, tapping again shortens it.
// "3 tests" / "1 test" (and questions) in the interface language
function libCount(n, one, many){ return n + ' ' + window.t(n === 1 ? one : many); }

function libTitleHTML(t, locked){
  return '<div class="lib-title'+(locked?' lib-title--locked':'')+'" title="'+libEsc(t.title)+'" data-on-click=\'[["toggleLibTitle","$this"]]\'>'+libEsc(t.title)+'</div>';
}

function renderCard(t){
  var sel = (LIB.selected_test_ids || []).indexOf(t.id) !== -1;
  var safeTitle = t.title.replace(/\\/g,'\\\\').replace(/'/g,"\\'");

  var door = libDoor(t);
  if (LIB.program && (sel || !(LIB.has_unassigned_plan_grant || door))) return programCard(t, sel);

  if (GOLD_ACTIVATION) {
    // Активиране на НОВ Gold/Custom код в момента (избор на 1-ви/2-ри тест
    // за самата активация) - отделен, еднократен flow, не browsing на вече
    // активна библиотека, затова остава непроменен: "Are you sure..."
    // confirm през selectLibraryTest().
    var pbadge = sel ? '<span class="lib-badge lib-badge--selected">✓ '+window.t('SELECTED')+'</span>' : '';
    var pCardClass = sel ? 'lib-card--selected' : 'lib-card--premium';
    var pBtn;
    if (sel) {
      // The test is already active in the user's current access: ask whether to load it into the code too or just open it where it is.
      pBtn = '<button onclick="openActiveTestPopup('+t.id+',\''+safeTitle+'\')" class="lib-btn lib-btn--load">'+window.t('Load')+'</button>';
    } else {
      pBtn = '<button onclick="selectLibraryTest('+t.id+',\''+safeTitle+'\')" class="lib-btn lib-btn--load">'+window.t('Load')+'</button>';
    }
    return '<div class="tcard '+pCardClass+'" id="tc'+t.id+'"><div class="lib-card-info">'
      +'<div class="lib-badge-row">'+pbadge+'</div>'
      +libTitleHTML(t, false)
      +'<div class="lib-question-count">'+libCount(t.question_count,'question','questions')+'</div>'
      +'</div>'+pBtn+'</div>';
  }

  if (LIB.is_premium) {
    // Тест, който НЕ е избран/активен за конкретния платен потребител и
    // -> визуално ЗАКЛЮЧЕН (бледа карта, бадж "Premium", Load
    // бутон води към цените на плановете - upsell за допълнителен тест).
    // Избраният/активен тест -> само зелен цвят на картата (без бадж
    // текст), Load отвежда директно към dashboard-а на потребителя.
    // Платен план, който още чака свой тест (LIB.has_unassigned_plan_grant):
    // нищо не се заключва - картите са отворени (зелен Load) за първия избор.
    var canPick = !!LIB.has_unassigned_plan_grant || door === 'open' || door === 'waiting';
    var pLocked = !sel && !canPick;
    var pOpen = !sel && canPick;

    var pbadge = sel
      ? ''
      : pLocked && door !== 'closed'
        ? '<span class="lib-badge lib-badge--premium">'+window.t('Premium')+'</span>'
        : '';
    var pCardClass = sel
      ? 'lib-card--selected'
      : pLocked
        ? 'lib-card--locked'
        : pOpen
          ? 'lib-card--open'
          : 'lib-card--premium';
    var pBtn;
    if (pLocked && door === 'closed') {
      pBtn = '<button type="button" class="lib-btn lib-btn--locked" data-on-click=\'[["openClosedDepartment","' + t.category + '"]]\'>' + window.t('Load') + '</button>';
    } else if (sel && LIB.solve && LIB.solve[t.id]) {
      pBtn = '<div class="lib-dd-wrap"><button onclick="event.stopPropagation();libToggleDD(this)" class="lib-btn lib-btn--load">' + window.t('Open') + ' <span class="lib-dd-arrow" aria-hidden="true">▾</span></button>' + buildProgramDD(t) + '</div>';
    } else if (canPick && !sel && !LIB.has_unassigned_plan_grant) {
      pBtn = '<button type="button" class="lib-btn lib-btn--open" data-on-click=\'[["' + (door === 'open' ? 'loadTest' : 'askDepartment') + '",' + t.id + ']]\'>' + window.t('Load') + '</button>';
    } else if (pLocked) {
      pBtn = '<button onclick="openUpgradePopup(\'' + libArg(window.t('This test is not included in your current plan. Choose a suitable plan to unlock it.')) + '\')" class="lib-btn lib-btn--locked">' + window.t('Load') + '</button>';
    } else if (sel) {
      // Тестът е вече зареден в плана - Библиотеката е само информативна, без повторен избор.
      pBtn = '<button onclick="window.location.href=DASHBOARD_URL" class="lib-btn lib-btn--load">'+window.t('Loaded')+'</button>';
    } else {
      pBtn = '<button onclick="selectLibraryTest('+t.id+',\''+safeTitle+'\')" class="lib-btn '+(canPick ? 'lib-btn--open' : 'lib-btn--load')+'">'+window.t('Load')+'</button>';
    }
    return '<div class="tcard '+pCardClass+'" id="tc'+t.id+'"><div class="lib-card-info">'
      +'<div class="lib-badge-row">'+pbadge+'</div>'
      +libTitleHTML(t, pLocked)
      +'<div class="lib-question-count">'+libCount(t.question_count,'question','questions')+'</div>'
      +'</div>'+pBtn+'</div>';
  }

  // ----- Free-план поток -----
  var locked = LIB.window_active && !sel;

  // Бадж
  var badge = sel
    ? '<span class="lib-badge lib-badge--selected">✓ '+window.t('SELECTED')+'</span>'
    : locked
      ? '<span class="lib-badge lib-badge--locked-premium">🔒 '+window.t('PREMIUM')+'</span>'
      : '';

  // Цвят на картата
  var cardClass = sel
    ? 'lib-card--selected'
    : locked
      ? 'lib-card--locked-free'
      : 'lib-card--premium';

  var btn;
  if (locked) {
    // Заключен — само Premium бутон без dropdown
    btn = '<button onclick="openUpgradePopup()" class="lib-btn lib-btn--locked">' + window.t('Open') + '</button>';
  } else if (!LIB.window_active && !sel) {
    // Няма активен прозорец → Load за избор на тест
    btn = '<button onclick="openModal('+t.id+',\''+safeTitle+'\')" class="lib-btn lib-btn--load">'+window.t('Load')+'</button>';
  } else {
    // Избран тест (free) → бутон с dropdown
    var label = window.t('Open');
    // Заредения (sel) тест, чийто дневен лимит на симулатора вече е
    // изчерпан - кликването на "Open" вече НЕ отваря dropdown-а изобщо,
    // а директно показва известие за дневния лимит + препратка към избор
    // на план, вместо потребителят да трябва да влиза в Choose Mode и чак
    // после да научи от Simulator опцията.
    var simLimitReachedForCard = sel && LIB.simulator_available_today === false;
    if (simLimitReachedForCard) {
      btn = '<button onclick="showLibInlineToast(event,\'' + libArg(window.t('Daily Limit Reached')) + '\',\'' + libArg(window.t('Your Free plan allows 1 simulator test per day. If you want full access, please choose a suitable plan for your needs.')) + '\')" class="lib-btn lib-btn--load">'
        + label + '</button>';
    } else {
      btn = '<div class="lib-dd-wrap">'
        + '<button onclick="event.stopPropagation();libToggleDD(this)" class="lib-btn lib-btn--load">'
        + label
        + '</button>'
        + buildLibDD(t.id, t.simulator_label)
        + '</div>';
    }
  }

  return '<div class="tcard '+cardClass+'" id="tc'+t.id+'"><div class="lib-card-info">'
    +'<div class="lib-badge-row">'+badge+'</div>'
    +libTitleHTML(t, locked)
    +'<div class="lib-question-count">'+libCount(t.question_count,'question','questions')+'</div>'
    +'</div>'+btn+'</div>';
}

function renderRanks(ranks, cat, el){
  var html='';
  ranks.forEach(function(r,i){
    var tests = libTestsFor(cat, r.level);
    var inner = tests.length ? tests.map(renderCard).join('') : '<div class="lib-empty-slot">'+window.t('Coming soon')+'</div>';
    // animation-delay е динамично изчислена стойност по индекс (стъпаловиден
    // fade-in ефект) - не може да е статичен CSS клас, затова остава inline.
    html+='<div class="rank-card" id="rc'+r.id+'" style="animation:fi 0.3s '+(i*60)+'ms ease both">'
      +'<div class="rank-header" onclick="tog(\''+r.id+'\')">'
      +'<div class="lib-rank-header-row"><div class="epaulette">'+stripes(r.stripes)+'</div>'
      +'<div><div class="lib-rank-title">'+window.t(r.label)+'</div>'
      +'<div class="lib-rank-subtitle">'+libCount(tests.length,'test','tests')+'</div></div></div>'
      +'<div class="chevron">▾</div></div>'
      +'<div class="rank-body"><div class="rank-inner">'+inner+'</div></div></div>';
  });
  document.getElementById(el).innerHTML=html;
}

function tog(id){
  var c=document.getElementById('rc'+id);
  c.classList.toggle('open');
  if (c.classList.contains('open')) libScrollCardToTop(c);   // the opened position goes to the top, its tests under it (all screen sizes)
}

function renderDeckRatings(){
  var html = '<div class="lib-ratings-section">'
    + '<div class="lib-ratings-divider-row">'
    + '<div class="lib-ratings-divider-line"></div>'
    + '<span>' + window.t('Deck Ratings') + '</span>'
    + '<div class="lib-ratings-divider-line"></div>'
    + '</div>';
  DECK_RATINGS.forEach(function(r, i){
    var tests = libTestsFor('deck', r.level);
    var inner = tests.length ? tests.map(renderCard).join('') : '<div class="lib-empty-slot">'+window.t('Coming soon')+'</div>';
    html += '<div class="rank-card" id="rc'+r.id+'" style="animation:fi 0.3s '+(i*60)+'ms ease both">'
      + '<div class="rank-header" onclick="tog(\''+r.id+'\');">'
      + '<div class="lib-rank-header-row">'
      + '<div class="epaulette lib-rating-epaulette">'
      + '<i class="fa-solid fa-anchor lib-rating-icon"></i>'
      + '</div>'
      + '<div><div class="lib-rank-title">'+window.t(r.label)+'</div>'
      + '<div class="lib-rank-subtitle">'+libCount(tests.length,'test','tests')+'</div>'
      + '</div></div>'
      + '<div class="chevron">▾</div></div>'
      + '<div class="rank-body"><div class="rank-inner">'+inner+'</div></div>'
      + '</div>';
  });
  html += '</div>';
  document.getElementById('deckRatings').innerHTML = html;
}

function renderEngineRatings(){
  var html = '<div class="lib-ratings-section">'
    + '<div class="lib-ratings-divider-row">'
    + '<div class="lib-ratings-divider-line"></div>'
    + '<span>' + window.t('Engine Ratings') + '</span>'
    + '<div class="lib-ratings-divider-line"></div>'
    + '</div>';
  ENGINE_RATINGS.forEach(function(r, i){
    var tests = libTestsFor('engine', r.level);
    var inner = tests.length ? tests.map(renderCard).join('') : '<div class="lib-empty-slot">'+window.t('Coming soon')+'</div>';
    html += '<div class="rank-card" id="rc'+r.id+'" style="animation:fi 0.3s '+(i*60)+'ms ease both">'
      + '<div class="rank-header" onclick="tog(\''+r.id+'\');">'
      + '<div class="lib-rank-header-row">'
      + '<div class="epaulette lib-rating-epaulette">'
      + '<i class="fa-solid fa-gear lib-rating-icon"></i>'
      + '</div>'
      + '<div><div class="lib-rank-title">'+window.t(r.label)+'</div>'
      + '<div class="lib-rank-subtitle">'+libCount(tests.length,'test','tests')+'</div>'
      + '</div></div>'
      + '<div class="chevron">▾</div></div>'
      + '<div class="rank-body"><div class="rank-inner">'+inner+'</div></div>'
      + '</div>';
  });
  html += '</div>';
  document.getElementById('engineRatings').innerHTML = html;
}

function showDept(d){
  var sr = document.getElementById('searchResults');
  if (sr) { sr.style.display='none'; sr.innerHTML=''; }
  libEnterDept();      // hides the Maritime / tonnage / department steps
  var sub=document.getElementById(d==='deck'?'deckTonnage':'engineTonnage');
  if(sub) sub.textContent=libTonnageLabel();
  document.getElementById('deckDept').style.display=d==='deck'?'block':'none';
  document.getElementById('engineDept').style.display=d==='engine'?'block':'none';
  if(d==='deck') {
    renderRanks(RANKS,'deck','deckRanks');
    renderDeckRatings();
  } else {
    renderRanks(ENGINE,'engine','engineRanks');
    renderEngineRatings();
  }
}

function selectLibraryTest(id, title){
  // Показва потвърждение ПРЕДИ реалния избор (POST /library/select) -
  // потребителят трябва изрично да потвърди коя тест избира.
  document.getElementById('confirmSelectTestName').textContent = title;
  document.getElementById('confirmSelectOverlay').dataset.testId = id;
  document.getElementById('confirmSelectOverlay').dataset.testTitle = title;
  document.getElementById('confirmSelectOverlay').classList.add('show');
}

function cancelSelectConfirm(){
  document.getElementById('confirmSelectOverlay').classList.remove('show');
}

function confirmSelectTest(){
  const overlay = document.getElementById('confirmSelectOverlay');
  const id = overlay.dataset.testId;
  overlay.classList.remove('show');
  fetch('/library/select', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({test_id:id})})
    .then(function(r){ return r.json(); })
    .then(function(d){
      if (d.gold_prompt_second) {
        showGoldSecondPrompt(d.first_test_title, d.picks_left);
      } else if (d.success) {
        window.location.href = DASHBOARD_URL;
      } else {
        alert(d.message || t('Could not select the test.'));
      }
    })
    .catch(function(){ alert(t('Could not select the test.')); });
}

var activeTestId = null;
function openActiveTestPopup(id, title){
  activeTestId = id;
  document.getElementById('activeTestName').textContent = title;
  document.getElementById('activeTestModal').classList.add('show');
}
function closeActiveTestPopup(){
  document.getElementById('activeTestModal').classList.remove('show');
}
function loadActiveTestIntoPromo(){
  if (activeTestId === null) return;
  var overlay = document.getElementById('confirmSelectOverlay');
  overlay.dataset.testId = activeTestId;
  closeActiveTestPopup();
  confirmSelectTest();      // the same request as a normal pick: the test becomes a test of the promo code
}
function openActiveTestInPlan(){
  window.location.href = DASHBOARD_URL;
}

// The "more tests to choose" popup stays until its button is pressed, or closes by itself after 7 seconds without action.
var GOLD_SECOND_AUTO_CLOSE_MS = 7000;
var _goldSecondTimer = null;
function showGoldSecondPrompt(firstTitle, picksLeft){
  if (picksLeft) document.getElementById('goldSecondText').textContent = t('Tests left to choose: {n}').replace('{n}', picksLeft);   // the real number of tests the code still allows
  document.getElementById('goldSecondOverlay').classList.add('show');
  clearTimeout(_goldSecondTimer);
  _goldSecondTimer = setTimeout(closeGoldSecondPrompt, GOLD_SECOND_AUTO_CLOSE_MS);
}
function closeGoldSecondPrompt(){
  clearTimeout(_goldSecondTimer);
  document.getElementById('goldSecondOverlay').classList.remove('show');
}

function openModal(id, title){
  if(LIB.window_active && LIB.selected_test_id===id){
    window.location.href=DASHBOARD_URL;
    return;
  }
  // Преизбирането вече е ВИНАГИ позволено (както при Basic/Plus) - преди
  // тук имаше 'if(LIB.window_active) return;', което тихо блокираше
  // отварянето на попъпа за друг тест, докато прозорецът е активен.
  pendingId=id;
  document.getElementById('testName').textContent=title;
  document.getElementById('overlay').classList.add('show');
}

function closeModal(){
  pendingId=null;
  document.getElementById('overlay').classList.remove('show');
}

function confirmSelect(){
  if(!pendingId) return;
  var btn=document.getElementById('nextBtn');
  btn.disabled=true; btn.textContent='...';
  fetch('/library/select',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({test_id:pendingId})})
  .then(function(r){return r.json();})
  .then(function(d){
    if (d.gold_prompt_second) {
      closeModal();
      btn.disabled=false; btn.textContent=t('Next');
      showGoldSecondPrompt(d.first_test_title, d.picks_left);
    } else if(d.success){ window.location.href=DASHBOARD_URL; }
    else{ btn.disabled=false; btn.textContent=t('Next'); alert(d.message||t('Error')); }
  })
  .catch(function(){ btn.disabled=false; btn.textContent=t('Next'); alert(t('Network error')); });
}

function openUpgradePopup(text){
  var t = document.getElementById('upgradeModalText');
  if (t) { if (!t.dataset.defaultText) t.dataset.defaultText = t.textContent; t.textContent = text || t.dataset.defaultText; }      // the default text is the one in library.html (it carries the Free plan length)
  document.getElementById('upgradeOverlay').style.display='flex';
}
function closeUpgradePopup(){
  document.getElementById('upgradeOverlay').style.display='none';
}

document.addEventListener('click', function(e) {
  if (e.target.closest && e.target.closest('.dml--off')) return;      // a dimmed row does nothing
  closeActiveLibDD();
  hideLibInlineToast();
});

var _searchTimer = null;
var _searchController = null;
var _searchGen = 0;

function _positionSearchResults() {
  var input = document.getElementById('libSearch');
  var el = document.getElementById('searchResults');
  if (!input || !el) return;
  var rect = input.getBoundingClientRect();
  el.style.position = 'fixed';
  el.style.top = (rect.bottom + 4) + 'px';
  el.style.left = rect.left + 'px';
  el.style.width = rect.width + 'px';
  el.style.zIndex = '99999';
}

// Hide on scroll
document.addEventListener('scroll', function() {
  var el = document.getElementById('searchResults');
  if (el) el.style.display = 'none';
}, true);

function filterTests(q){
  var el = document.getElementById('searchResults');
  if (!q || q.length < 2) {
    clearTimeout(_searchTimer);
    if (_searchController) _searchController.abort();
    _searchGen++; // инвалидира pending fetch
    if (el) { el.style.display='none'; el.innerHTML=''; }
    _searchNavIdx = -1;
    return;
  }
  clearTimeout(_searchTimer);
  if (_searchController) _searchController.abort();
  _searchController = new AbortController();
  var signal = _searchController.signal;
  var gen = ++_searchGen;
  _searchTimer = setTimeout(function() {
    fetch('/library/search?q=' + encodeURIComponent(q), {signal: signal})
      .then(function(r){ return r.json(); })
      .then(function(found){
        if (gen !== _searchGen) return; // стара заявка
        _positionSearchResults();
        _searchNavIdx = -1;
        el.style.display = 'block';
        if (!found.length) {
          el.innerHTML = '<p class="lib-search-empty">' + t('No results found') + '</p>';
          return;
        }
        el.innerHTML = '';
        found.forEach(function(t){
          var badge = '<span class="lib-search-badge lib-search-badge--category">' + window.t(t.category==='engine'?'Engine':t.category==='deck'?'Deck':(t.category||'')).toUpperCase() + '</span>';
          var item = document.createElement('div');
          item.setAttribute('data-id', t.id);
          item.className = 'lib-search-item';
          item.innerHTML = '<div class="lib-search-item-row">' + badge + '<span class="lib-search-item-title">' + t.title + '</span></div>'
            + (t.question_count === null ? '' : '<span class="lib-search-item-count">' + t.question_count + ' q</span>');
          (function(tid, tcat){ item.onclick = function(){ searchSelectTest(tid, tcat); }; })(t.id, t.category||'deck');
          el.appendChild(item);
        });
      })
      .catch(function(e){ if (e.name !== 'AbortError') el.style.display='none'; });
  }, 250);
}

function searchSelectTest(id, category) {
  // Stop any pending search
  clearTimeout(_searchTimer);
  if (_searchController) _searchController.abort();
  _searchGen++;

  // Hide dropdown but keep input text
  var el = document.getElementById('searchResults');
  if (el) { el.style.display = 'none'; el.innerHTML = ''; }
  _searchNavIdx = -1;

  // Navigate
  var dept = category || 'deck';
  var test = TESTS.find(function(t){ return t.id === id; });
  if (!test) return;

  libSetTonnage(test.tonnage);
  showDept(dept);

  setTimeout(function(){
    var ranks = dept === 'deck' ? RANKS : ENGINE;
    var rank = ranks.find(function(r){ return r.level === test.level_key; });
    if (rank) {
      var rankCard = document.getElementById('rc' + rank.id);
      if (rankCard && !rankCard.classList.contains('open')) tog(rank.id);
    }
    setTimeout(function(){
      var card = document.getElementById('tc' + id);
      if (card) {
        card.scrollIntoView({behavior: 'smooth', block: 'center'});
        card.style.outline = '2px solid rgba(232,160,32,0.9)';
        card.style.borderRadius = '10px';
        setTimeout(function(){ card.style.outline = ''; }, 2500);
      }
    }, 300);
  }, 400);
}


// Отваря/затваря dropdown в library
var _activeDD = null;
var _activeDDOrigin = null;

function closeActiveLibDD() {
  if (_activeDD) {
    _activeDDOrigin.appendChild(_activeDD);
    _activeDDOrigin.classList.remove('is-open');
    resetDropdown(_activeDD);
    _activeDD = null;
    _activeDDOrigin = null;
  }
}

window.addEventListener('resize', function(){ closeActiveLibDD(); });
window.addEventListener('scroll', function(e){ if (!(_activeDD && e.target instanceof Node && _activeDD.contains(e.target))) closeActiveLibDD(); }, true);

function libToggleDD(btn) {
  var dd = btn.nextElementSibling;
  if (!dd || !dd.classList.contains('ddm')) return;
  var wasOpen = (dd === _activeDD);
  closeActiveLibDD();
  if (wasOpen) return;

  // Позиционираме спрямо btn в body (общата логика е в dropdown-place.js: винаги вътре в екрана)
  _activeDDOrigin = btn.parentElement;
  _activeDDOrigin.classList.add('is-open');
  placeDropdown(dd, btn);
  _activeDD = dd;
}

// ── Обобщен (generic) inline toast за библиотеката - параметризиран по
// title/text, за да се преизползва навсякъде, вместо copy-paste версия
// за всеки отделен случай (Anti-Duplication DRY правилото). ──
function hideLibInlineToast() {
  var t = document.getElementById('libInlineToast');
  if (!t || t.style.display === 'none') return;
  clearTimeout(_libToastTimer);
  t.style.opacity = '0';
  setTimeout(() => { t.style.display = 'none'; }, 200);
}

let _libToastTimer = null;
function showLibInlineToast(evt, title, text) {
  evt.stopPropagation();
  evt.preventDefault();
  const btn = evt.currentTarget;
  const r = btn.getBoundingClientRect();
  closeActiveLibDD();
  let t = document.getElementById('libInlineToast');
  if (!t) {
    t = document.createElement('div');
    t.id = 'libInlineToast';
    t.className = 'lib-toast';
    document.body.appendChild(t);
  }
  t.innerHTML = '<div class="lib-toast-row"><i class="fa-solid fa-circle-info lib-toast-icon"></i><div><p class="lib-toast-title"></p><p class="lib-toast-text"></p></div></div>';
  t.querySelector('.lib-toast-title').textContent = title;
  t.querySelector('.lib-toast-text').textContent = text;
  clearTimeout(_libToastTimer);
  // position/opacity/display тук са runtime изчислени стойности (зависят от
  // позицията на кликнатия елемент) - не могат да са статичен CSS клас,
  // затова остават директни JS style property set-вания.
  t.style.display = 'block';
  t.style.opacity = '0';
  requestAnimationFrame(() => {
    const tw = t.offsetWidth || 230;
    let left = r.left;
    if (left + tw > window.innerWidth - 16) left = window.innerWidth - tw - 16;
    t.style.left = left + 'px';
    t.style.top = (r.bottom + 6) + 'px';
    requestAnimationFrame(() => { t.style.opacity = '1'; });
  });
  // Известието стои МИНИМУМ 10 секунди (или до клик другаде - виж
  // разширения глобален document click listener по-горе), не 2.8с както
  // преди - потребителят поиска достатъчно време да го прочете спокойно.
  _libToastTimer = setTimeout(hideLibInlineToast, 10000);
}

// --- Search keyboard navigation ---
var _searchNavIdx = -1;

function searchKeyNav(e) {
  var el = document.getElementById('searchResults');
  var input = document.getElementById('libSearch');

  if (e.key === 'Escape') {
    if (el) el.style.display = 'none';
    _searchNavIdx = -1;
    return;
  }

  if (e.key === 'Enter') {
    e.preventDefault();
    var q = input ? input.value.trim() : '';
    // If dropdown is visible and item selected — click it
    if (el && el.style.display !== 'none') {
      var items = el.querySelectorAll('div[data-id]');
      if (_searchNavIdx >= 0 && items[_searchNavIdx]) {
        items[_searchNavIdx].click();
        return;
      }
      // No selection — click first item
      if (items.length) {
        items[0].click();
        return;
      }
    }
    // Dropdown hidden but has text — re-search and go to first result
    if (q.length >= 2) {
      fetch('/library/search?q=' + encodeURIComponent(q))
        .then(function(r){ return r.json(); })
        .then(function(found){
          if (found.length) {
            searchSelectTest(found[0].id, found[0].category);
          }
        });
    }
    return;
  }

  if (!el || el.style.display === 'none') return;
  var items = el.querySelectorAll('div[data-id]');
  if (!items.length) return;

  if (e.key === 'ArrowDown') {
    e.preventDefault();
    _searchNavIdx = Math.min(_searchNavIdx + 1, items.length - 1);
  } else if (e.key === 'ArrowUp') {
    e.preventDefault();
    _searchNavIdx = Math.max(_searchNavIdx - 1, 0);
  } else {
    return;
  }

  items.forEach(function(item, i) {
    item.classList.toggle('lib-search-item--active', i === _searchNavIdx);
  });
  if (items[_searchNavIdx]) {
    items[_searchNavIdx].scrollIntoView({block:'nearest'});
  }
}

document.addEventListener('click', function(e) {
  var el = document.getElementById('searchResults');
  var input = document.getElementById('libSearch');
  if (!el) return;
  if (!el.contains(e.target) && e.target !== input) {
    el.style.display = 'none';
    _searchNavIdx = -1;
  }
});

document.addEventListener('scroll', function() {
  var el = document.getElementById('searchResults');
  if (el) el.style.display = 'none';
  _searchNavIdx = -1;
}, true);
