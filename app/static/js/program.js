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
