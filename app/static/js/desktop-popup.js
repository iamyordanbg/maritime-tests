/* app/static/js/desktop-popup.js - the glass popup "Get the app" (menu of the account, layouts/user_sidebar.html).
   A computer / laptop / tablet gets the content of /desktop in a popup in the middle of the screen (the markup comes from /desktop/popup, the same as the page);
   a phone keeps the page. The key / QR / copy logic is in desktop-link.js; the look is in desktop-link.css (.dl-pop*). */
(function () {
    'use strict';

    var overlay = null;

    function isPhone() { return window.matchMedia('(max-width: 767px)').matches; }

    window.closeDesktopPopup = function () {
        if (overlay) { overlay.remove(); overlay = null; }
    };

    window.openDesktopPopup = function () {
        var link = document.querySelector('[data-popup-url]');
        if (document.getElementById('desktopPage')) { return; }                    // the page itself is already open: it is the same content
        if (isPhone() || !link) { window.location.href = '/desktop'; return; }
        fetch(link.dataset.popupUrl, { credentials: 'same-origin', headers: { 'X-Requested-With': 'XMLHttpRequest' } })
            .then(function (r) { if (!r.ok) { throw new Error('popup'); } return r.text(); })
            .then(function (html) {
                window.closeDesktopPopup();
                overlay = document.createElement('div');
                overlay.className = 'auth-overlay dl-pop';
                overlay.style.display = 'block';
                overlay.setAttribute('data-on-click', '[["!ifSelf","closeDesktopPopup"]]');
                overlay.innerHTML = '<div class="dl-pop-panel" role="dialog" aria-modal="true">' +
                    '<button type="button" class="dl-pop-close" aria-label="Close" data-on-click=\'[["closeDesktopPopup"]]\'>\u2715</button>' + html + '</div>';
                document.body.appendChild(overlay);
                var close = overlay.querySelector('.dl-pop-close');
                if (close) { close.focus(); }
            })
            .catch(function () { window.location.href = link.getAttribute('href'); });   // anything wrong: the page works the same
    };

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && overlay) { window.closeDesktopPopup(); }
    });
}());
