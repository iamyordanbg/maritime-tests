// Simulator header menu (BG tests, templates/user/simulator.html): Settings, Exit (the test name is not shown here).
// Also the "finish the test?" popup that the green counter opens when every question is answered (phones).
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


// ---- finish confirmation (the counter is only a button while all questions are answered: .is-ready, simulator.js) ----
function onCounterTap() {
    var box = document.querySelector('.sim-hdr-counter');
    if (!box || !box.classList.contains('is-ready')) return;
    var modal = document.getElementById('finishConfirmModal');
    if (modal) modal.style.display = 'block';
}

function closeFinishConfirm() {
    var modal = document.getElementById('finishConfirmModal');
    if (modal) modal.style.display = 'none';
}

function confirmFinish() {
    closeFinishConfirm();
    finishExam();
}

document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') closeFinishConfirm();
    var box = document.querySelector('.sim-hdr-counter');
    if ((e.key === 'Enter' || e.key === ' ') && box && box === document.activeElement) { e.preventDefault(); onCounterTap(); }
});
