// app/static/js/program.js - only in the Windows program (layouts/base.html, in_program).
// The refresh button: takes the newest page from the website; the program updates its copy for offline at the same time.
function refreshProgram(btn) {
    if (btn) btn.classList.add('is-busy');
    window.location.reload();
}
