// Simulator header counter (BG tests, templates/user/simulator.html). The header menu is the shared panel of the test (js/reading-prefs.js).

// ---- the counter is only a button while all questions are answered (.is-ready, simulator.js): it ends the test ----
function onCounterTap() {
    var box = document.querySelector('.sim-hdr-counter');
    if (!box || !box.classList.contains('is-ready')) return;
    finishExam();
}

document.addEventListener('keydown', function (e) {
    var box = document.querySelector('.sim-hdr-counter');
    if ((e.key === 'Enter' || e.key === ' ') && box && box === document.activeElement) { e.preventDefault(); onCounterTap(); }
});
