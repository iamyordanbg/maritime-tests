/* app/static/js/desktop-link.js - page "Windows program" (templates/user/desktop.html): opens the program with a one-time linking key, and disconnect. */
(function () {
    'use strict';

    function page() { return document.getElementById('desktopPage'); }

    function showError(message) {
        var el = document.getElementById('dlError');
        if (el) { el.textContent = message || ''; }
    }

    window.desktopGetCode = function () {
        var p = page();
        var codeEl = document.getElementById('dlCode');
        showError('');
        fetch('/desktop/code', { method: 'POST', credentials: 'same-origin', headers: { 'X-Requested-With': 'XMLHttpRequest' } })
            .then(function (r) { return r.json().then(function (j) { return { status: r.status, body: j }; }); })
            .then(function (res) {
                if (res.status === 200 && res.body.code) {
                    codeEl.textContent = res.body.code;                                   // shown small, only as a fallback to paste into the program
                    document.getElementById('dlFallback').hidden = false;
                    window.location.href = 'maradtest://link?key=' + encodeURIComponent(res.body.code);
                } else {
                    codeEl.textContent = '';
                    showError(res.status === 429 ? p.dataset.errLimit : p.dataset.errGeneric);
                }
            })
            .catch(function () { codeEl.textContent = ''; showError(p.dataset.errGeneric); });
    };

    window.desktopUnlink = function (deviceId) {
        var p = page();
        showError('');
        fetch('/desktop/devices/' + encodeURIComponent(deviceId) + '/unlink', {
            method: 'POST', credentials: 'same-origin', headers: { 'X-Requested-With': 'XMLHttpRequest' }
        })
            .then(function (r) { return r.json(); })
            .then(function (j) {
                if (j.ok) {
                    var row = document.getElementById('dlDevice' + deviceId);
                    if (row) { row.remove(); }
                } else {
                    showError(p.dataset.errGeneric);
                }
            })
            .catch(function () { showError(p.dataset.errGeneric); });
    };
}());
