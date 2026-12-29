// app/static/js/program.js - only in the Windows program (layouts/base.html, in_program).
window.IN_PROGRAM = true;

// The refresh button: takes the newest page from the website; the program updates its copy for offline at the same time.
function refreshProgram(btn) {
    if (btn) btn.classList.add('is-busy');
    // /program-refresh is answered by the program itself (gateway.js): it takes its own newest version too
    fetch('/program-refresh', { method: 'POST' }).catch(() => {}).finally(() => window.location.reload());
}

// The menu on the logo: the pages fill the screen without a title bar (desktop/main.js), so Minimize, Show as a window, Close and the version are here.
// While a test is solved there is no logo: nothing there can close the program by mistake.
function programWindow(what) {
    document.getElementById('programMenu').classList.add('hidden');
    fetch('/program-window?do=' + what, { method: 'POST' });
}

async function toggleProgramMenu() {
    const menu = document.getElementById('programMenu');
    if (!menu.classList.contains('hidden')) { menu.classList.add('hidden'); return; }
    const res = await fetch('/program-window');
    if (res.ok) {
        const now = await res.json();
        document.getElementById('programVersion').textContent = 'v' + now.version;
        document.getElementById('programAsWindow').style.display = now.windowed ? 'none' : '';
        document.getElementById('programFull').style.display = now.windowed ? '' : 'none';
    }
    menu.classList.remove('hidden');
}
document.addEventListener('click', function (e) {
    const menu = document.getElementById('programMenu');
    if (menu && !menu.contains(e.target) && !e.target.closest('#sidebarLogo')) menu.classList.add('hidden');
});
document.addEventListener('keydown', function (e) {
    const menu = document.getElementById('programMenu');
    if (menu && e.key === 'Escape') menu.classList.add('hidden');
});

// Home: from how many of the last runs the scales are counted (user/_dash_testcard.html has one for every choice, css/program.css shows the chosen
// one). Kept on this computer, so it is the same with and without internet. Set before the page is drawn: no jump from one number to another.
const READY_KEY = 'program_ready_runs';
function markReady(runs) {
    if (/^(5|10|15|0)$/.test(runs || '')) document.documentElement.dataset.readyRuns = runs;
}
try { markReady(localStorage.getItem(READY_KEY)); } catch (e) { /* no storage: the first choice */ }

function chooseReady(runs) {
    markReady(runs);
    try { localStorage.setItem(READY_KEY, runs); } catch (e) { /* only until the page is closed */ }
    document.getElementById('readyMenu').classList.add('hidden');
}

function toggleReadyMenu(btn) {
    const menu = document.getElementById('readyMenu'), GAP = 18;          // under the 90% mark
    if (!menu.classList.toggle('hidden')) {
        const now = btn.closest('.dash-ready').dataset.runs, r = btn.getBoundingClientRect();
        menu.querySelectorAll('[data-runs]').forEach((b) => b.setAttribute('aria-checked', String(b.dataset.runs === now)));
        const below = r.bottom + GAP + menu.offsetHeight <= window.innerHeight;
        menu.style.left = `${Math.max(0, r.right - menu.offsetWidth)}px`;
        menu.style.top = `${below ? r.bottom + GAP : Math.max(GAP, r.top - GAP - menu.offsetHeight)}px`;
    }
}
function closeReadyMenu() {
    const menu = document.getElementById('readyMenu');
    if (menu) menu.classList.add('hidden');
}
document.addEventListener('click', (e) => { if (!e.target.closest('#readyMenu, .dash-ready-runs')) closeReadyMenu(); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeReadyMenu(); });
window.addEventListener('scroll', closeReadyMenu, true);
window.addEventListener('resize', closeReadyMenu);

// The faded lighthouse with its turning beam behind the pages with the side menu. Same place of the lamp as on the first screen of the
// program (desktop/renderer/lighthouse.js): the lamp follows the photo for any window size.
(function () {
    const PHOTO = { w: 1552, h: 1013, lampX: 395, lampY: 285, focusX: 0.12, focusY: 0.5 };
    const base = new URL('../img/', document.currentScript.src);

    function add(parent, tag, cls, src) {
        const el = document.createElement(tag);
        el.className = cls;
        if (src) { el.alt = ''; el.src = new URL(src, base).href; }
        parent.appendChild(el);
        return el;
    }

    document.addEventListener('DOMContentLoaded', function () {
        if (!document.getElementById('userSidebar')) return;
        const scene = document.createElement('div');
        scene.className = 'program-scene';
        scene.setAttribute('aria-hidden', 'true');
        const photo = add(scene, 'img', 'lh-photo', 'lighthouse-program.webp');
        add(scene, 'div', 'lh-shade');
        const pivot = add(scene, 'div', 'lamp-pivot');
        add(pivot, 'div', 'lamp-glow');
        add(pivot, 'div', 'flash');
        add(pivot, 'img', 'beam', 'beam-asset.png');
        document.body.prepend(scene);

        function place() {
            const w = scene.clientWidth, h = scene.clientHeight;
            const s = Math.max(w / PHOTO.w, h / PHOTO.h);
            const x = -(PHOTO.w * s - w) * PHOTO.focusX, y = -(PHOTO.h * s - h) * PHOTO.focusY;
            photo.style.cssText = `width:${PHOTO.w * s}px;left:${x}px;top:${y}px`;
            pivot.style.cssText = `left:${x + PHOTO.lampX * s}px;top:${y + PHOTO.lampY * s}px;transform:scale(${s})`;
        }
        window.addEventListener('resize', place);
        place();
    });
}());

// A label next to what the pointer rests on: the name of the test on TEST / MIX / MISTAKES / SIM while solving (data-test-name, under it,
// a little later) and the e-mail of the account on the icon in the side menu (data-tip, beside it); data-tip-below: any other text, under it.
(function () {
    const NAME_DELAY_MS = 600, TIP_DELAY_MS = 100, GAP = 8;
    let timer = null, tip = null;

    function hide() {
        clearTimeout(timer);
        if (tip) tip.remove();
        tip = null;
    }

    function show(target) {
        hide();
        const beside = target.hasAttribute('data-tip');          // the others: under it
        tip = document.createElement('div');
        tip.className = 'prefs-panel program-tip';          // the same surface as the settings panel: it follows the background of the test
        tip.setAttribute('role', 'tooltip');
        tip.textContent = beside ? target.dataset.tip : target.dataset.testName || target.dataset.tipBelow;
        (target.closest('[data-theme]') || document.body).appendChild(tip);
        const r = target.getBoundingClientRect();
        const left = beside ? r.right + GAP : r.left, top = beside ? r.top + (r.height - tip.offsetHeight) / 2 : r.bottom + GAP;
        tip.style.left = `${Math.max(GAP, Math.min(left, window.innerWidth - tip.offsetWidth - GAP))}px`;
        tip.style.top = `${Math.max(GAP, Math.min(top, window.innerHeight - tip.offsetHeight - GAP))}px`;
    }

    document.addEventListener('mouseover', function (e) {
        const target = e.target.closest && e.target.closest('[data-test-name], [data-tip], [data-tip-below]');
        if (!target || tip) return;
        clearTimeout(timer);
        timer = setTimeout(() => show(target), target.hasAttribute('data-test-name') ? NAME_DELAY_MS : TIP_DELAY_MS);
        target.addEventListener('mouseleave', hide, { once: true });
    });
    window.addEventListener('scroll', hide, true);
}());
