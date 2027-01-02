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
