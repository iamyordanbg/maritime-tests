// app/static/js/demo-limit-popup.js
// The "Demo limit reached" popup of the landing page (templates/landing.html #demoLimitModal, the shared popup design).
// It is only for the public demo (visitors without an account): the demo sends the visitor here with ?demo-limit=<count> (js/demo-limit.js)
// after the last allowed answer. The address is cleaned so the popup does not come back on reload.
function closeDemoLimitPopup() {
    const el = document.getElementById('demoLimitModal');
    if (el) el.style.display = 'none';
}

function showDemoLimitPopup(limit) {
    const el = document.getElementById('demoLimitModal');
    if (!el) return;
    document.getElementById('demoLimitCount').textContent = limit;
    el.style.display = 'block';
    document.getElementById('demoLimitRegister').focus();
}

document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') closeDemoLimitPopup();
});

(function () {
    const n = parseInt(new URLSearchParams(window.location.search).get('demo-limit'), 10);
    if (!(n > 0)) return;
    history.replaceState(null, '', window.location.pathname + window.location.hash);
    showDemoLimitPopup(n);
    fetch('/demo/limit-reached', { method: 'POST' }).catch(() => {});      // counted once per popup (admin dashboard, Tests -> Demo)
})();
