// Simulator header counter (BG tests, templates/user/simulator.html). The header menu itself is the shared js/phone-menu.js.

// ---- the counter is only a button while all questions are answered (.is-ready, simulator.js): it opens the same finish popup again ----
function onCounterTap() {
    var box = document.querySelector('.sim-hdr-counter');
    if (!box || !box.classList.contains('is-ready')) return;
    if (window.IN_PROGRAM) finishExam();          // no popup in the Windows program
    else openFinishPrompt();
}

document.addEventListener('keydown', function (e) {
    var box = document.querySelector('.sim-hdr-counter');
    if ((e.key === 'Enter' || e.key === ' ') && box && box === document.activeElement) { e.preventDefault(); onCounterTap(); }
});
