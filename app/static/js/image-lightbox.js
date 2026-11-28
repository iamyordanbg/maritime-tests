// app/static/js/image-lightbox.js
// Shared question-image viewer (test.html, simulator.html, admin result_detail.html).
// Markup: app/templates/layouts/_image_lightbox.html; styles: css/image-lightbox.css.
// Opens big (fitted to the screen), can be dragged by any part of it (mouse or touch),
// and a click (not a drag) anywhere on the image closes it. Esc and the X button close it too.
(function () {
    var MAX_UPSCALE = 4;      // never enlarge a small picture more than 4x (stays sharp)
    var DRAG_THRESHOLD = 5;   // px of movement before a press counts as a drag
    var drag = null;

    function modal() { return document.getElementById('imgModal'); }
    function img() { return document.getElementById('modalImg'); }

    function fit() {
        var m = modal(), im = img();
        if (!m || !im || !im.naturalWidth) return;
        var vw = window.innerWidth, vh = window.innerHeight;
        var maxW = vw * (vw < 768 ? 0.88 : 0.7) - 32;
        var maxH = vh * 0.72;
        var scale = Math.min(maxW / im.naturalWidth, maxH / im.naturalHeight, MAX_UPSCALE);
        im.style.width = Math.round(im.naturalWidth * scale) + 'px';
        im.style.height = 'auto';
        center();
    }

    function center() {
        var m = modal();
        m.style.transform = 'none';
        var r = m.getBoundingClientRect();
        m.style.left = Math.max(8, Math.round((window.innerWidth - r.width) / 2)) + 'px';
        m.style.top = Math.max(8, Math.round((window.innerHeight - r.height) / 2)) + 'px';
    }

    function isOpen() { var m = modal(); return !!m && m.classList.contains('open'); }

    window.closeImgModal = function () {
        var m = modal();
        if (m) m.classList.remove('open');
    };

    window.toggleLightbox = function (src) {
        var m = modal(), im = img();
        if (!m || !im) return;
        if (isOpen()) { window.closeImgModal(); return; }
        im.onload = fit;
        im.src = src;
        m.classList.add('open');
        if (im.complete && im.naturalWidth) fit();
    };

    function onDown(e) {
        if (e.target.closest('.img-lightbox-close')) return;
        var m = modal(), r = m.getBoundingClientRect();
        drag = { x: e.clientX, y: e.clientY, dx: e.clientX - r.left, dy: e.clientY - r.top, moved: false, onImg: e.target === img() };
        m.setPointerCapture(e.pointerId);
    }
    function onMove(e) {
        if (!drag) return;
        if (!drag.moved && Math.abs(e.clientX - drag.x) + Math.abs(e.clientY - drag.y) < DRAG_THRESHOLD) return;
        drag.moved = true;
        var m = modal(), r = m.getBoundingClientRect();
        var left = Math.min(Math.max(e.clientX - drag.dx, Math.min(0, window.innerWidth - r.width)), Math.max(0, window.innerWidth - r.width));
        var top = Math.min(Math.max(e.clientY - drag.dy, Math.min(0, window.innerHeight - r.height)), Math.max(0, window.innerHeight - r.height));
        m.style.left = left + 'px';
        m.style.top = top + 'px';
    }
    function onUp() {
        var d = drag; drag = null;
        if (d && !d.moved && d.onImg) window.closeImgModal();
    }

    document.addEventListener('DOMContentLoaded', function () {
        var m = modal();
        if (!m) return;
        m.addEventListener('pointerdown', onDown);
        m.addEventListener('pointermove', onMove);
        m.addEventListener('pointerup', onUp);
        m.addEventListener('pointercancel', function () { drag = null; });
        var close = m.querySelector('.img-lightbox-close');
        if (close) close.addEventListener('click', window.closeImgModal);
        window.addEventListener('resize', function () { if (isOpen()) fit(); });
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') window.closeImgModal(); });
})();
