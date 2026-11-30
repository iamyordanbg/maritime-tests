// app/static/js/image-lightbox.js
// Shared question-image viewer (test.html, simulator.html, admin result_detail.html).
// Markup: app/templates/layouts/_image_lightbox.html; styles: css/image-lightbox.css.
// Opens at ZOOM x (+100%) the size the picture has on the page (never beyond the screen), is framed in the page's
// current background colour (so it matches the Dark/Light/Sepia/Ink reading theme), can be dragged by any
// part of it (mouse or touch), and a click (not a drag) anywhere on the image closes it. Esc and the X button close it too.
(function () {
    var ZOOM = 2;             // opened picture = 2x (+100%) the size it has on the page
    var MAX_UPSCALE = 4;      // fallback (no thumbnail known): never enlarge more than 4x of the file's own size
    var DRAG_THRESHOLD = 5;   // px of movement before a press counts as a drag
    var drag = null;
    var thumb = null;         // {w, h}: the box the clicked picture is drawn in on the page

    function modal() { return document.getElementById('imgModal'); }
    function img() { return document.getElementById('modalImg'); }

    function fit() {
        var m = modal(), im = img();
        if (!m || !im || !im.naturalWidth) return;
        var vw = window.innerWidth, vh = window.innerHeight;
        var maxW = vw * (vw < 768 ? 0.88 : 0.7) - 32;
        var maxH = vh * 0.72;
        var scale = Math.min(maxW / im.naturalWidth, maxH / im.naturalHeight);
        if (thumb) {
            // size the picture has on the page (object-fit: contain inside its box), times ZOOM
            var shown = Math.min(thumb.w / im.naturalWidth, thumb.h / im.naturalHeight);
            scale = Math.min(scale, shown * ZOOM);
        } else {
            scale = Math.min(scale, MAX_UPSCALE);
        }
        im.style.width = Math.round(im.naturalWidth * scale) + 'px';
        im.style.height = 'auto';
        center();
    }

    // Background colour of the page the picture sits on: the first non-transparent one from the reading container up.
    function pageBackground() {
        var el = document.getElementById('mainContent') || document.getElementById('simContent') || document.body;
        while (el) {
            var c = getComputedStyle(el).backgroundColor;
            if (c && c !== 'transparent' && !/rgba\(\s*\d+,\s*\d+,\s*\d+,\s*0\s*\)/.test(c)) return c;
            el = el.parentElement;
        }
        return null;
    }

    function applyFrameColors() {
        var m = modal(), bg = pageBackground();
        if (!bg) return;
        var n = bg.match(/\d+(\.\d+)?/g) || [];
        var lum = (0.299 * n[0] + 0.587 * n[1] + 0.114 * n[2]) / 255;
        var light = lum > 0.6;
        m.style.setProperty('--lb-bg', bg);
        m.style.setProperty('--lb-label', light ? '#6b6558' : '#94a3b8');
        m.style.setProperty('--lb-border', light ? 'rgba(0,0,0,0.18)' : 'rgba(100,116,139,0.4)');
        m.style.setProperty('--lb-shadow', light ? '0 25px 60px rgba(0,0,0,0.25)' : '0 25px 60px rgba(0,0,0,0.6)');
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

    // toggleLightbox(src, el): el = the clicked thumbnail (optional; gives the on-page size the zoom is based on).
    window.toggleLightbox = function (src, el) {
        var m = modal(), im = img();
        if (!m || !im) return;
        if (isOpen()) { window.closeImgModal(); return; }
        var r = el && el.getBoundingClientRect ? el.getBoundingClientRect() : null;
        thumb = r && r.width && r.height ? { w: r.width, h: r.height } : null;
        applyFrameColors();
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
