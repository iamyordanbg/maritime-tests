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

    // ---- Disconnect: asks first ----
    var leaving = null;                                                                    // the button of the computer that is being disconnected

    function unlinkModal() { return document.getElementById('dlUnlinkModal'); }

    window.desktopAskUnlink = function (btn) {
        leaving = btn;
        document.getElementById('dlUnlinkText').textContent = btn.dataset.after;
        unlinkModal().style.display = 'block';
        document.getElementById('dlUnlinkYes').focus();
    };

    window.desktopCloseUnlink = function () {
        unlinkModal().style.display = 'none';
        if (leaving && leaving.isConnected) { leaving.focus(); }
        leaving = null;
    };

    document.addEventListener('keydown', function (e) {                                    // before the glass popup under it (js/desktop-popup.js)
        if (e.key === 'Escape' && leaving) { e.stopImmediatePropagation(); window.desktopCloseUnlink(); }
    }, true);

    // nothing is linked any more: step 2 offers Connect again instead of the QR of the phone app
    function showConnect() {
        ['dlLinked', 'dlAppQr', 'dlAppNote'].forEach(function (id) { var el = document.getElementById(id); if (el) { el.remove(); } });
        document.getElementById('dlArtIdle').hidden = false;
        document.getElementById('dlConnect').hidden = false;
        document.getElementById('dlGetCode').focus();
    }

    window.desktopUnlink = function () {
        if (!leaving) { return; }
        var p = page(), id = leaving.dataset.device;
        window.desktopCloseUnlink();
        showError('');
        fetch('/desktop/devices/' + encodeURIComponent(id) + '/unlink', {
            method: 'POST', credentials: 'same-origin', headers: { 'X-Requested-With': 'XMLHttpRequest' }
        })
            .then(function (r) { return r.json(); })
            .then(function (j) {
                if (!j.ok) { showError(p.dataset.errGeneric); return; }
                document.getElementById('dlDevice' + id).remove();
                if (!document.querySelector('.dl-device')) { showConnect(); }
            })
            .catch(function () { showError(p.dataset.errGeneric); });
    };
}());
