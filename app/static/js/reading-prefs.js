// ==== СПОДЕЛЕН МОДУЛ: Настройки за четене (font size / theme / font family /
// highlight intensity / background brightness / font weight) ====
// Ползва се от simulator.html, test.html (Test/Mix/Mistakes) и
// result_review.html (/result/<id>) - преди тази промяна всеки от трите
// имаше СОБСТВЕНО, почти дублирано копие на тази логика (виж git история
// за конкретните бъгове, поправяни поотделно във всяко копие - причината
// да се обединят в 1 файл: 1 поправка вече работи навсякъде).
//
// ВАЖНО за реда на <script> таговете: този файл трябва да се зарежда
// СЛЕД page-specific скрипта (simulator.js/test.js/result_review.js) в
// HTML-а - loadPrefs() по-долу автоматично вика applyPrefs() веднага щом
// файлът се изпълни, а applyPrefs() извиква (ако съществува)
// window.onPrefsApplied(prefs) - page-specific hook, дефиниран в
// simulator.js/test.js, за екранно-специфични довършителни действия
// (напр. renderQuestion() в симулатора, highlightSelected() в test.js).
// Ако reading-prefs.js се зареди ПРЕДИ page-specific скрипта, hook-ът
// още няма да съществува в момента на 1-вото извикване - затова редът
// на <script> таговете има значение.
//
// ВАЖНО за DOM съвместимост: applyPrefs() генерира CSS правила и за
// ДВАТА établished DOM patern-а в проекта:
//   - "Simulator pattern": #simContent (+ #fullReview) с #qBox/#answersContainer
//   - "List pattern": #mainContent с [id^="qbox_"]/.opt-label (test.html,
//     result_review.html, история feature - list от много въпроси наведнъж)
// CSS селектори, които не съвпадат с нищо на текущата страница, са
// напълно безобидни no-op правила - затова е безопасно да се генерират
// и двата пattern-а винаги, вместо да се "гадае" в кой режим сме.

function closePrefsPanel() {
    const p = document.getElementById('prefsPanel');
    if (p) p.style.display = 'none';
    document.documentElement.classList.remove('prefs-open');
}
// The first screen of the menu, or one of its rows opened: 'text', 'background'
function prefsScreen(name) {
    const p = document.getElementById('prefsPanel');
    p.querySelectorAll('.pm-screen').forEach(s => { s.hidden = s.dataset.screen !== name; });
    p.scrollTop = 0;
}
// A row with a switch
function flipPref(btn) {
    const value = btn.getAttribute('aria-checked') === 'true' ? btn.dataset.off : btn.dataset.on;
    setPref(btn.dataset.prefSwitch, value === 'true' ? true : value === 'false' ? false : value);
}
function togglePrefsPanel(btnId) {
    const p = document.getElementById('prefsPanel');
    const wasOpen = p.style.display === 'block';
    if (wasOpen) { closePrefsPanel(); return; }
    prefsScreen('main');
    // Панелът е единствен, споделен елемент - позиционираме го спрямо
    // РЕАЛНО кликнатия бутон (различни страници/екрани може да имат
    // повече от един бутон, отварящ същия панел - напр. симулаторовия
    // #fullReview има собствен frPrefsBtn, различен от prefsBtn).
    const btn = document.getElementById(btnId || 'prefsBtn');
    if (!btn) { p.style.display = 'block'; return; }
    const r = btn.getBoundingClientRect();
    p.style.position = 'fixed';
    p.style.top = (r.bottom + 8) + 'px';
    // its right edge is under the button, never out of a narrow screen; counted from the left, where the scrollbar does not matter
    const wide = document.documentElement.clientWidth, width = Math.min(380, wide - 16);
    p.style.maxWidth = (wide - 16) + 'px';
    p.style.left = Math.max(8, Math.min(r.right, wide - 8) - width) + 'px';
    p.style.right = 'auto';
    // The panel is as tall as the VISIBLE screen allows (innerHeight, not 100vh: on phones 100vh is taller than what is on the screen),
    // and scrolls inside, so its last items can always be reached.
    p.style.maxHeight = Math.max(160, window.innerHeight - (r.bottom + 8) - 12) + 'px';
    p.style.display = 'block';
    // While it is open the page behind does not scroll (css: html.prefs-open, reading-theme.css)
    document.documentElement.classList.add('prefs-open');
}
document.addEventListener('click', function(e) {
    const panel = document.getElementById('prefsPanel');
    if (!panel || panel.style.display !== 'block') return;
    const btn1 = document.getElementById('prefsBtn');
    const btn2 = document.getElementById('frPrefsBtn');
    const btn3 = document.getElementById('simMenuBtn');
    const onBtn = (btn1 && (e.target === btn1 || btn1.contains(e.target)))
               || (btn2 && (e.target === btn2 || btn2.contains(e.target)))
               || (btn3 && (e.target === btn3 || btn3.contains(e.target)));
    if (!panel.contains(e.target) && !onBtn) {
        closePrefsPanel();
    }
});

document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && document.getElementById('prefsPanel')) closePrefsPanel(); });
window.addEventListener('orientationchange', function () { if (document.getElementById('prefsPanel')) closePrefsPanel(); });

const FONT_STACKS = {
    default: 'inherit',
    georgia: "Georgia, 'Times New Roman', serif",
    times: "'Times New Roman', Times, serif",
    verdana: "Verdana, Geneva, sans-serif",
    arial: "Arial, Helvetica, sans-serif",
    roboto: "'Roboto', sans-serif",
    opensans: "'Open Sans', sans-serif",
    montserrat: "'Montserrat', sans-serif",
    poppins: "'Poppins', sans-serif",
    lato: "'Lato', sans-serif",
    nunito: "'Nunito', sans-serif",
    worksans: "'Work Sans', sans-serif",
    raleway: "'Raleway', sans-serif",
    sourcesans: "'Source Sans 3', sans-serif",
    notosans: "'Noto Sans', sans-serif",
    merriweather: "'Merriweather', serif",
    playfair: "'Playfair Display', serif",
    ptserif: "'PT Serif', serif",
    oswald: "'Oswald', sans-serif",
    rubik: "'Rubik', sans-serif",
    ubuntu: "'Ubuntu', sans-serif",
};

// The question the user is looking at stays at its place on the screen whatever the change does to the ones above it
// (bigger text, another order, one question at a time). At the very top of the list nothing has to be kept.
function keepQuestionInPlace(change) {
    const bar = document.querySelector('#mainContent header');
    const under = bar ? bar.getBoundingClientRect().bottom : 0;
    const kept = window.scrollY > 0 || document.querySelector('#mainContent.single-q');
    const box = kept && [...document.querySelectorAll('#mainContent [id^="qbox_"]')].find(el => el.getClientRects().length && el.getBoundingClientRect().bottom > under + 40);
    const before = box ? box.getBoundingClientRect().top : 0;
    change();
    if (!box || !box.getClientRects().length) return;
    const moved = box.getBoundingClientRect().top - before;
    if (Math.abs(moved) > 0.3) window.scrollBy({ top: moved, behavior: 'instant' });
}

// The change is seen in one picture
function withoutFading(change) {
    const html = document.documentElement;
    html.classList.add('prefs-applying');          // reading-theme.css
    change();
    void html.offsetHeight;          // the new look is taken before the fading is allowed again
    html.classList.remove('prefs-applying');
}

function applyPrefs(prefs) {
    withoutFading(() => keepQuestionInPlace(() => drawPrefs(prefs)));
}

function drawPrefs(prefs) {
    // Темата (data-theme) и яркостта (filter:brightness) се прилагат на
    // ВСЕКИ от възможните root контейнери, които реално съществуват на
    // текущата страница - #simContent/#fullReview (simulator pattern) или
    // #mainContent (list pattern). getElementById връща null безобидно,
    // ако елементът липсва на тази страница.
    const theme = prefs.theme || DEFAULT_PREFS.theme;
    const roots = ['simContent', 'fullReview', 'mainContent']
        .map(id => document.getElementById(id))
        .filter(Boolean);
    if (roots.length === 0) return;  // страницата изобщо няма Reading Settings контейнер

    const brLevel = prefs.bg_brightness !== undefined ? prefs.bg_brightness : 5;
    const brFilter = (0.7 + (brLevel / 10) * 0.6).toFixed(2);
    roots.forEach(el => {
        el.dataset.theme = theme;
        // БЪГ ФИКС: filter:brightness() върху ЦЕЛИЯ root контейнер чупи
        // position:sticky на хедъра вътре в него (известен CSS gotcha -
        // filter/transform/perspective на родител създава нов containing
        // block, спрямо който sticky престава да следва viewport-а при
        // скрол). Прилагаме filter само на ДИРЕКТНИТЕ деца, БЕЗ header-а -
        // хедърът остава недокоснат (sticky работи), останалото съдържание
        // пак получава ефекта на яркостта визуално.
        Array.from(el.children).forEach(child => {
            if (child.tagName && child.tagName.toLowerCase() !== 'header') {
                child.style.filter = `brightness(${brFilter})`;
            }
        });
    });
    const brSliderEl = document.getElementById('brSlider');
    const brValEl = document.getElementById('brVal');
    if (brSliderEl) brSliderEl.value = brLevel;
    if (brValEl) brValEl.textContent = brLevel;

    const qSize = prefs.q_font_size !== undefined ? prefs.q_font_size : 5;
    const aSize = prefs.a_font_size !== undefined ? prefs.a_font_size : 5;
    const hi = prefs.highlight_intensity !== undefined ? prefs.highlight_intensity : 5;
    // Пазим глобално - highlightSelected()/renderQuestion() (page-specific)
    // четат тази стойност при построяване на избрания отговор.
    window._highlightIntensity = hi;
    const rowOpacity = (0.02 + (hi / 10) * 0.28).toFixed(3);
    const qPx = 12 + qSize * 2;
    const aPx = 12 + aSize * 2;
    const qFont = FONT_STACKS[prefs.q_font_family || 'default'];
    const aFont = FONT_STACKS[prefs.a_font_family || 'default'];
    const qBold = prefs.q_bold !== undefined ? prefs.q_bold : true;
    const aBold = prefs.a_bold !== undefined ? prefs.a_bold : false;
    const qWeight = qBold ? '700' : '400';
    const aWeight = aBold ? '700' : '500';

    // Общ 'Font Weight' слайдер (0-10) - НЕЗАВИСИМ от Bold бутоните.
    // На стойност 5 (default, недокоснат) НЕ override-ва нищо - пази
    // старото поведение за всеки, който не го е пипал.
    const fw = prefs.font_weight !== undefined ? prefs.font_weight : 5;
    const fwOverride = fw !== 5;
    // БЪГ ФИКС: 300 + fw*60 даваше стойности като 360/420/480/660/720/840,
    // за които НЯМА реален компилиран font файл (Google Fonts заредени
    // само на стандартните 100-стъпки: 300/400/500/600/700/800/900) -
    // браузърът "snap"-ваше всяка нестандартна стойност към най-близкото
    // реално налично тегло, давайки видимо само 2-3 различни резултата
    // вместо плавни 10 стъпки. Закръгляне до най-близкото кратно на 100.
    const fwValue = Math.round((300 + fw * 60) / 100) * 100;
    const fwSliderEl = document.getElementById('fwSlider');
    const fwValEl = document.getElementById('fwVal');
    if (fwSliderEl) fwSliderEl.value = fw;
    if (fwValEl) fwValEl.textContent = fw;

    // Размер на снимките във въпросите: слайдер 0-10 -> 30%..110% от пълния размер на кутията (5 = 70%, стойността по подразбиране).
    // CSS (image-lightbox.css) ползва --q-img-scale; без тази настройка (напр. страница без панела) важи 0.7 от CSS.
    const imgLevel = prefs.image_size !== undefined ? prefs.image_size : 5;
    const imgScale = (0.3 + imgLevel * 0.08).toFixed(2);
    const imgSliderEl = document.getElementById('imgSizeSlider');
    const imgValEl = document.getElementById('imgSizeVal');
    if (imgSliderEl) imgSliderEl.value = imgLevel;
    if (imgValEl) imgValEl.textContent = imgLevel;

    let styleEl = document.getElementById('dynamicPrefsStyle');
    if (!styleEl) {
        styleEl = document.createElement('style');
        styleEl.id = 'dynamicPrefsStyle';
        document.head.appendChild(styleEl);
    }
    const css = `
        :root { --hi-opacity: ${rowOpacity}; --q-img-scale: ${imgScale}; }
        /* Simulator pattern */
        #simContent #qBox p, #simContent #qText { font-size: calc(calc(${qPx}px * var(--q-font-scale, 1)) + 2px) !important; font-family: ${qFont} !important; font-weight: ${qWeight} !important; }
        #simContent #answersContainer button span:last-child { font-size: calc(calc(${aPx}px * var(--a-font-scale, 1)) + 2px) !important; font-family: ${aFont} !important; font-weight: ${aWeight} !important; }
        #simContent #answersContainer button span:first-child { font-family: ${aFont} !important; }
        #fullReview .qbox_review p { font-size: calc(${qPx}px + 2px) !important; font-family: ${qFont} !important; font-weight: ${qWeight} !important; }
        #fullReview .opt-label .opt-text { font-size: calc(${aPx}px + 2px) !important; font-family: ${aFont} !important; font-weight: ${aWeight} !important; }
        #fullReview .opt-label.is-correct { background: rgba(16,185,129,${rowOpacity}) !important; }
        #fullReview .opt-label.is-wrong { background: rgba(244,63,94,${rowOpacity}) !important; }
        /* List pattern (test.html, result_review.html) */
        #mainContent [id^="qbox_"] > p { font-size: calc(calc(${qPx}px * var(--q-font-scale, 1)) + 2px) !important; font-family: ${qFont} !important; font-weight: ${qWeight} !important; }
        #mainContent .opt-label span:last-child { font-size: calc(calc(${aPx}px * var(--a-font-scale, 1)) + 2px) !important; font-family: ${aFont} !important; font-weight: ${aWeight} !important; }
        #mainContent .opt-label.is-correct { background: rgba(16,185,129,${rowOpacity}) !important; }
        #mainContent .opt-label.is-wrong { background: rgba(244,63,94,${rowOpacity}) !important; }
        ${fwOverride ? `
        #simContent #qBox p, #simContent #qText, #simContent #answersContainer button span:last-child,
        #fullReview .qbox_review p, #fullReview .opt-label .opt-text,
        #mainContent [id^="qbox_"] > p, #mainContent .opt-label span:last-child { font-weight: ${fwValue} !important; }
        ` : ''}
    `;
    if (styleEl.textContent !== css) styleEl.textContent = css;

    const qSizeSlider = document.getElementById('qSizeSlider');
    const aSizeSlider = document.getElementById('aSizeSlider');
    const hiSlider = document.getElementById('hiSlider');
    if (qSizeSlider) qSizeSlider.value = qSize;
    if (aSizeSlider) aSizeSlider.value = aSize;
    if (hiSlider) hiSlider.value = hi;
    const qSizeVal = document.getElementById('qSizeVal');
    const aSizeVal = document.getElementById('aSizeVal');
    const hiVal = document.getElementById('hiVal');
    if (qSizeVal) qSizeVal.textContent = qSize;
    if (aSizeVal) aSizeVal.textContent = aSize;
    if (hiVal) hiVal.textContent = hi;
    const qFontSelect = document.getElementById('qFontFamilySelect');
    const aFontSelect = document.getElementById('aFontFamilySelect');
    if (qFontSelect) qFontSelect.value = prefs.q_font_family || 'default';
    if (aFontSelect) aFontSelect.value = prefs.a_font_family || 'default';

    // The segmented buttons of the panel: the theme, how the questions are shown, the correct answer shown at once or hidden
    const chosen = {
        theme: theme,
        test_layout: prefs.test_layout !== undefined ? prefs.test_layout : DEFAULT_PREFS.test_layout,
        reveal_answers: String(prefs.reveal_answers !== undefined ? !!prefs.reveal_answers : DEFAULT_PREFS.reveal_answers),
        mistakes_order: prefs.mistakes_order || DEFAULT_PREFS.mistakes_order,
        test_order: prefs.test_order || DEFAULT_PREFS.test_order,
    };
    document.querySelectorAll('.pref-opt-btn').forEach(function(b) {
        const on = chosen[b.dataset.prefBtn] === b.dataset.prefVal;
        b.classList.toggle('is-active', on);
        b.setAttribute('aria-pressed', on);
        const shown = on && document.querySelector(`[data-pref-value="${b.dataset.prefBtn}"]`);          // its name on the first screen
        if (shown) shown.textContent = b.textContent;
    });
    document.querySelectorAll('[data-pref-switch]').forEach(function(b) { b.setAttribute('aria-checked', chosen[b.dataset.prefSwitch] === b.dataset.on); });
    document.querySelectorAll('.prefs-range').forEach(function(s) { s.style.setProperty('--p', s.value * 10 + '%'); });

    document.querySelectorAll('[data-pref-note]').forEach(function(n) { n.hidden = chosen[n.dataset.prefNote] !== 'true'; });          // what the choice means

    // Page-specific довършителни действия (напр. симулаторът преизчертава
    // текущия въпрос, test.js преоцветява вече избрания отговор) - вижте
    // коментара в началото на файла за реда на <script> таговете.
    if (typeof window.onPrefsApplied === 'function') {
        window.onPrefsApplied(prefs);
    }
}

// Копие на app/services/reading_defaults.py (тема по подразбиране: светла) — тест следи да съвпадат
const DEFAULT_PREFS = {q_font_size:5, a_font_size:5, highlight_intensity:5, theme:'white', q_font_family:'default', a_font_family:'default', q_bold:true, a_bold:false, bg_brightness:5, font_weight:5, image_size:5, test_layout:'list', reveal_answers:false, mistakes_order:'order', test_order:'order'};

// Публичното демо не праща нищо към сървъра: настройките за четене важат само в тази страница. Помни се само „Верен отговор“ - за всеки
// следващ тест, до затваряне на раздела.
const DEMO_REVEAL_KEY = 'demoReveal';
function demoPrefs() {
    const prefs = Object.assign({}, DEFAULT_PREFS);
    try { if (sessionStorage.getItem(DEMO_REVEAL_KEY) === '1') prefs.reveal_answers = true; } catch (e) { /* storage is off */ }
    return prefs;
}
function demoKeepReveal(on) {
    try { sessionStorage.setItem(DEMO_REVEAL_KEY, on ? '1' : '0'); } catch (e) { /* storage is off */ }
}
function prefsDemoOnly() {
    return !!((window.TEST_DATA || window.SIMULATOR_DATA || {}).isDemo);
}

// A font from the net is fetched before it is used, otherwise the text is drawn twice: with another font and then with this one
const FONT_WAIT_MS = 1500;
function fontReady(name) {
    const stack = FONT_STACKS[name];
    if (!stack || stack === 'inherit' || !document.fonts) return null;
    const first = stack.split(',')[0], text = 'Aa Яя 1';
    const all = Promise.all([500, 700].map(weight => document.fonts.load(`${weight} 16px ${first}`, text))).catch(() => {});
    return Promise.race([all, new Promise(done => setTimeout(done, FONT_WAIT_MS))]);
}

async function setPref(key, value) {
    if (key === 'q_font_family' || key === 'a_font_family') await fontReady(value);
    const current = window._testPrefs || Object.assign({}, DEFAULT_PREFS);
    current[key] = value;
    window._testPrefs = current;
    applyPrefs(current);
    if (prefsDemoOnly()) { if (key === 'reveal_answers') demoKeepReveal(value); return; }
    try {
        await fetch('/api/test-preferences', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({[key]: value})
        });
    } catch (e) {}
}

// 'Reset all settings' бутонът в панела - връща ВСИЧКИ настройки на
// стойностите по подразбиране (сървърът пази какви точно са те - виж
// /api/test-preferences, reset:true клона).
async function resetPrefsToDefault() {
    if (prefsDemoOnly()) {
        demoKeepReveal(false);
        window._testPrefs = demoPrefs();
        applyPrefs(window._testPrefs);
        return;
    }
    try {
        await fetch('/api/test-preferences', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({reset: true})
        });
        const res = await fetch('/api/test-preferences');
        const prefs = await res.json();
        window._testPrefs = prefs;
        applyPrefs(prefs);
    } catch (e) {}
}

function onSliderInput(key, value, labelId) {
    document.getElementById(labelId).textContent = value;
    setPref(key, parseInt(value, 10));
}

async function loadPrefs() {
    const ready = prefsDemoOnly() ? demoPrefs() : window.READING_PREFS;          // demo: the defaults, nothing from the server; website: they came with the page
    window.READING_PREFS = null;          // the next time (back from another page) the server is asked
    if (ready) {
        window._testPrefs = ready;
        applyPrefs(ready);
        ['simContent', 'mainContent'].forEach(id => { const el = document.getElementById(id); if (el) el.style.opacity = '1'; });          // nothing more to wait for
        return;
    }
    try {
        const res = await fetch('/api/test-preferences');
        const prefs = await res.json();
        window._testPrefs = prefs;
        applyPrefs(prefs);
    } catch (e) {}
}
loadPrefs();

// Страница, върната от back/forward cache, показва СТАРАТА тема (JS не се изпълнява отново) -
// презареждаме запазените настройки, за да е винаги активна текущата.
window.addEventListener('pageshow', function (e) { if (e.persisted) loadPrefs(); });
