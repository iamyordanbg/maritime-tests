// Phone header menu shared by the simulator (BG tests, simulator.html) and the solving pages Test / Mix / Mistakes / All Mistakes (test.html):
// Settings, Exit (the test name is not shown here).
// "Settings" opens the shared Reading settings panel (#prefsPanel, reading-prefs.js) right under the menu button.

function toggleSimMenu() {
    var menu = document.getElementById('simMenu');
    var btn = document.getElementById('simMenuBtn');
    if (!menu || !btn) return;
    if (menu.style.display === 'block') { closeSimMenu(); return; }
    if (typeof closePrefsPanel === 'function') closePrefsPanel();
    var r = btn.getBoundingClientRect();
    menu.style.position = 'fixed';
    menu.style.top = (r.bottom + 8) + 'px';
    menu.style.right = (window.innerWidth - r.right) + 'px';
    menu.style.left = 'auto';
    menu.style.display = 'block';
    btn.setAttribute('aria-expanded', 'true');
}

function closeSimMenu() {
    var menu = document.getElementById('simMenu');
    var btn = document.getElementById('simMenuBtn');
    if (menu) menu.style.display = 'none';
    if (btn) btn.setAttribute('aria-expanded', 'false');
}

function openSimSettings() {
    closeSimMenu();
    // after the current click has finished, so the "click outside" handler of the panel does not close it at once
    setTimeout(function () { togglePrefsPanel('simMenuBtn'); }, 0);
}

document.addEventListener('click', function (e) {
    var menu = document.getElementById('simMenu');
    if (!menu || menu.style.display !== 'block') return;
    var btn = document.getElementById('simMenuBtn');
    if (menu.contains(e.target) || (btn && btn.contains(e.target))) return;
    closeSimMenu();
});
document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') closeSimMenu();
});
window.addEventListener('resize', closeSimMenu);
