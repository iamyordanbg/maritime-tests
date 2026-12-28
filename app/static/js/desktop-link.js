/* app/static/js/desktop-link.js - page "Windows program" / "Phone app" (templates/user/desktop.html): one-time linking key (QR + key to copy; a computer also opens the program), and disconnect. */
(function () {
    'use strict';

    function page() { return document.getElementById('desktopPage'); }

    function showError(message) {
        var el = document.getElementById('dlError');
        if (el) { el.textContent = message || ''; }
    }

    var hintTimer = null;

    window.desktopCopyKey = function () {
        var key = document.getElementById('dlKey').dataset.key;
        if (!key) { return; }
        var btn = document.getElementById('dlKey');
        function done() {                                                                  // the copy icon turns into a check for a moment
            btn.classList.add('is-copied');
            clearTimeout(hintTimer);
            hintTimer = setTimeout(function () { btn.classList.remove('is-copied'); }, 1800);
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(key).then(done, function () { fallbackCopy(key, done); });
        } else {
            fallbackCopy(key, done);
        }
    };

    function fallbackCopy(key, done) {
        var box = document.createElement('textarea');
        box.value = key;
        box.style.position = 'fixed';
        box.style.opacity = '0';
        document.body.appendChild(box);
        box.select();
        try { if (document.execCommand('copy')) { done(); } } catch (e) { /* the key stays visible to copy by hand */ }
        document.body.removeChild(box);
    }

    window.desktopGetCode = function () {
        var p = page();
        var codeEl = document.getElementById('dlCode');
        showError('');
        fetch('/desktop/code', { method: 'POST', credentials: 'same-origin', headers: { 'X-Requested-With': 'XMLHttpRequest' } })
            .then(function (r) { return r.json().then(function (j) { return { status: r.status, body: j }; }); })
            .then(function (res) {
                if (res.status === 200 && res.body.code) {
                    var keyBtn = document.getElementById('dlKey');
                    keyBtn.dataset.key = res.body.code;
                    codeEl.textContent = res.body.code.replace(/(.{5})(?=.)/g, '$1 ');      // groups of 5 to read it easily; the copy gets the plain key
                    var img = document.getElementById('dlQrImg');
                    if (img) { img.src = res.body.qr; }                                    // phone: no QR (a phone cannot scan its own screen)
                    keyBtn.classList.remove('is-copied');
                    document.getElementById('dlQr').hidden = false;
                    document.getElementById('dlArtIdle').hidden = true;                    // the picture box keeps its size: the card does not grow
                    document.getElementById('dlGetCode').textContent = document.getElementById('dlGetCode').dataset.labelReload;
                    if (p.dataset.openApp === '1') {                                       // only a computer has the program to open
                        window.location.href = 'maradtest://link?key=' + encodeURIComponent(res.body.code);
                    }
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

    // No internet on the computer: the code of the program -> the answer to type in the program.
    window.desktopRenew = function () {
        var err = document.getElementById('dlRenewError');
        var out = document.getElementById('dlReply');
        err.textContent = '';
        out.hidden = true;
        fetch('/desktop/renew', {
            method: 'POST', credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
            body: JSON.stringify({ code: document.getElementById('dlRenewCode').value })
        })
            .then(function (r) { return r.json(); })
            .then(function (j) {
                if (j.reply) {
                    out.textContent = j.reply.replace(/(.{5})(?=.)/g, '$1 ');
                    out.hidden = false;
                } else {
                    err.textContent = err.getAttribute('data-' + j.error) || page().dataset.errGeneric;
                }
            })
            .catch(function () { err.textContent = page().dataset.errGeneric; });
    };
}());
