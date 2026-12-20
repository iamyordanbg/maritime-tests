// app/static/js/image-lightbox.js
// Shared question-image viewer (test.html, simulator.html, user result_review.html, admin result_detail.html).
// Markup: app/templates/layouts/_image_lightbox.html; styles: css/image-lightbox.css.
// The picture opens fitted into a large window (laptops/desktops: up to ~90% of the screen width and ~86% of its height, phones: the
// whole window), framed in the page's current background colour (Dark/Light/Sepia/Ink). It can then be enlarged far beyond that:
//   mouse    - wheel zooms towards the pointer, drag moves the picture, double-click zooms in / back to fit;
//   touch    - pinch zooms, one finger moves the picture, double-tap zooms in / back to fit;
//   keyboard - + / - zoom, 0 fits, arrows move, Esc closes;  buttons: + , - , fit, close.
// The picture can never be dragged out of sight (clamp), and the zoom is relative to the fitted size (1 = whole picture visible).
(function () {
    var MAX_UPSCALE = 3;      // the fitted picture is never enlarged more than 3x of the file's own size
    var MAX_SCALE = 10;       // further enlargement by zooming: up to 10x the fitted picture
    var TAP_SCALE = 3;         // double-click / double-tap zooms to this scale
    var STEP = 1.5;           // one press of + / -
    var DRAG_THRESHOLD = 5;   // px of movement before a press counts as a drag, not a tap
    var DOUBLE_MS = 320;      // two taps closer than this (and close to each other) are a double tap
    var PHONE_MAX = 767;      // same breakpoint as css/image-lightbox.css

    var st = { s: 1, tx: 0, ty: 0, bw: 0, bh: 0, vw: 0, vh: 0 };   // scale, offset of the picture inside the view, fitted size, view size
    var ptrs = {};            // active pointers: id -> {x, y}
    var gesture = null;       // {mode:'pan'|'pinch', ...}
    var lastTap = null;       // {t, x, y}

    function isPhone() { return window.innerWidth <= PHONE_MAX; }
    function modal() { return document.getElementById('imgModal'); }
    function img() { return document.getElementById('modalImg'); }
    function view() { return document.getElementById('imgView'); }
    function isOpen() { var m = modal(); return !!m && m.classList.contains('open'); }

    function apply() {
        var im = img();
        im.style.transform = 'translate(' + st.tx + 'px,' + st.ty + 'px) scale(' + st.s + ')';
        var m = modal();
        var out = m.querySelector('[data-zoom="out"]'), inn = m.querySelector('[data-zoom="in"]'), fitBtn = m.querySelector('[data-zoom="fit"]');
        if (out) out.disabled = st.s <= 1.001;
        if (inn) inn.disabled = st.s >= MAX_SCALE - 0.001;
        if (fitBtn) fitBtn.disabled = st.s <= 1.001;
    }

    // Keeps the picture inside the view: smaller than the view -> centred, larger -> its edges never leave the view.
    function clamp() {
        var iw = st.bw * st.s, ih = st.bh * st.s;
        st.tx = iw <= st.vw ? (st.vw - iw) / 2 : Math.min(0, Math.max(st.vw - iw, st.tx));
        st.ty = ih <= st.vh ? (st.vh - ih) / 2 : Math.min(0, Math.max(st.vh - ih, st.ty));
    }

    function zoomAt(factor, cx, cy) {
        var ns = Math.min(MAX_SCALE, Math.max(1, st.s * factor));
        var ratio = ns / st.s;
        st.tx = cx - (cx - st.tx) * ratio;
        st.ty = cy - (cy - st.ty) * ratio;
        st.s = ns;
        clamp(); apply();
    }

    function zoomCentre(factor) { zoomAt(factor, st.vw / 2, st.vh / 2); }

    function resetZoom() { st.s = 1; clamp(); apply(); }

    // Sizes the window and fits the whole picture into it (zoom 1).
    function fit() {
        var m = modal(), im = img(), v = view();
        if (!m || !im || !v || !im.naturalWidth) return;
        var vw = window.innerWidth, vh = window.innerHeight;
        var header = m.querySelector('.img-lightbox-header');
        var headerH = header ? header.offsetHeight + 8 : 44;
        var maxW, maxH;
        if (isPhone()) { maxW = vw - 24; maxH = vh - headerH - 24; }
        else { maxW = vw * 0.9 - 32; maxH = vh * 0.86 - headerH - 24; }
        var scale = Math.min(maxW / im.naturalWidth, maxH / im.naturalHeight, MAX_UPSCALE);
        st.bw = Math.round(im.naturalWidth * scale);
        st.bh = Math.round(im.naturalHeight * scale);
        // The view is as large as the picture but never below 60% of the free space, so there is room to move a zoomed picture.
        st.vw = isPhone() ? Math.round(maxW) : Math.round(Math.min(maxW, Math.max(st.bw, maxW * 0.6)));
        st.vh = isPhone() ? Math.round(maxH) : Math.round(Math.min(maxH, Math.max(st.bh, maxH * 0.6)));
        v.style.width = st.vw + 'px';
        v.style.height = st.vh + 'px';
        im.style.width = st.bw + 'px';
        im.style.height = st.bh + 'px';
        st.s = 1; st.tx = 0; st.ty = 0;
        clamp(); apply();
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
        m.style.setProperty('--lb-btn', light ? 'rgba(0,0,0,0.06)' : 'rgba(148,163,184,0.14)');
        m.style.setProperty('--lb-btn-fg', light ? '#3f3a30' : '#e2e8f0');
    }

    window.closeImgModal = function () {
        var m = modal();
        if (m) m.classList.remove('open');
        ptrs = {}; gesture = null; lastTap = null;
    };

    // toggleLightbox(src): opens the picture (or closes the viewer when it is already open).
    window.toggleLightbox = function (src) {
        var m = modal(), im = img();
        if (!m || !im) return;
        if (isOpen()) { window.closeImgModal(); return; }
        applyFrameColors();
        st.s = 1; st.tx = 0; st.ty = 0;
        im.style.transform = '';
        im.onload = fit;
        im.src = src;
        m.classList.add('open');
        if (im.complete && im.naturalWidth) fit();
    };

    function localPoint(e) {
        var r = view().getBoundingClientRect();
        return { x: e.clientX - r.left, y: e.clientY - r.top };
    }

    function pointerList() { return Object.keys(ptrs).map(function (k) { return ptrs[k]; }); }

    function startGesture() {
        var list = pointerList();
        if (list.length >= 2) {
            var a = list[0], b = list[1], r = view().getBoundingClientRect();
            gesture = { mode: 'pinch', dist: Math.hypot(a.x - b.x, a.y - b.y) || 1,
                        cx: (a.x + b.x) / 2 - r.left, cy: (a.y + b.y) / 2 - r.top };
        } else if (list.length === 1) {
            gesture = { mode: 'pan', x: list[0].x, y: list[0].y, moved: false, sx: list[0].x, sy: list[0].y };
        } else { gesture = null; }
    }

    function onDown(e) {
        if (e.pointerType === 'mouse' && e.button !== 0) return;
        ptrs[e.pointerId] = { x: e.clientX, y: e.clientY };
        try { view().setPointerCapture(e.pointerId); } catch (err) { /* pointer already gone */ }
        startGesture();
        view().classList.add('grabbing');
    }

    function onMove(e) {
        if (!ptrs[e.pointerId] || !gesture) return;
        ptrs[e.pointerId] = { x: e.clientX, y: e.clientY };
        var list = pointerList(), r = view().getBoundingClientRect();
        if (gesture.mode === 'pinch' && list.length >= 2) {
            var a = list[0], b = list[1];
            var dist = Math.hypot(a.x - b.x, a.y - b.y) || 1;
            var cx = (a.x + b.x) / 2 - r.left, cy = (a.y + b.y) / 2 - r.top;
            st.tx += cx - gesture.cx; st.ty += cy - gesture.cy;      // the midpoint moved: move the picture with it
            gesture.cx = cx; gesture.cy = cy;
            zoomAt(dist / gesture.dist, cx, cy);
            gesture.dist = dist;
        } else if (gesture.mode === 'pan') {
            if (!gesture.moved && Math.abs(e.clientX - gesture.sx) + Math.abs(e.clientY - gesture.sy) < DRAG_THRESHOLD) return;
            gesture.moved = true;
            st.tx += e.clientX - gesture.x; st.ty += e.clientY - gesture.y;
            gesture.x = e.clientX; gesture.y = e.clientY;
            clamp(); apply();
        }
    }

    function onUp(e) {
        var was = gesture;
        var wasTracked = !!ptrs[e.pointerId];
        delete ptrs[e.pointerId];
        if (!wasTracked) return;
        if (pointerList().length) { startGesture(); return; }            // a finger lifted during a pinch: carry on with the other one
        gesture = null;
        view().classList.remove('grabbing');
        if (e.type === 'pointercancel' || !was || was.mode !== 'pan' || was.moved) { lastTap = null; return; }
        var now = Date.now(), p = localPoint(e);
        if (lastTap && now - lastTap.t < DOUBLE_MS && Math.hypot(p.x - lastTap.x, p.y - lastTap.y) < 30) {
            lastTap = null;
            if (st.s > 1.001) resetZoom(); else zoomAt(TAP_SCALE, p.x, p.y);
        } else { lastTap = { t: now, x: p.x, y: p.y }; }
    }

    function onWheel(e) {
        e.preventDefault();
        var p = localPoint(e);
        var unit = e.deltaMode === 1 ? 16 : 1;                           // lines -> pixels
        var k = e.ctrlKey ? 0.01 : 0.0018;                               // laptop trackpad pinch sends ctrl+wheel
        zoomAt(Math.exp(-e.deltaY * unit * k), p.x, p.y);
    }

    function onKey(e) {
        if (!isOpen()) return;
        var k = e.key, move = 60;
        if (k === 'Escape') { window.closeImgModal(); return; }
        if (k === '+' || k === '=') zoomCentre(STEP);
        else if (k === '-' || k === '_') zoomCentre(1 / STEP);
        else if (k === '0') resetZoom();
        else if (k === 'ArrowLeft') { st.tx += move; clamp(); apply(); }
        else if (k === 'ArrowRight') { st.tx -= move; clamp(); apply(); }
        else if (k === 'ArrowUp') { st.ty += move; clamp(); apply(); }
        else if (k === 'ArrowDown') { st.ty -= move; clamp(); apply(); }
        else return;
        e.preventDefault();
    }

    document.addEventListener('DOMContentLoaded', function () {
        var m = modal(), v = view();
        if (!m || !v) return;
        v.addEventListener('pointerdown', onDown);
        v.addEventListener('pointermove', onMove);
        v.addEventListener('pointerup', onUp);
        v.addEventListener('pointercancel', onUp);
        v.addEventListener('wheel', onWheel, { passive: false });
        v.addEventListener('dblclick', function (e) { e.preventDefault(); });
        m.querySelectorAll('[data-zoom]').forEach(function (b) {
            b.addEventListener('click', function () {
                var z = b.getAttribute('data-zoom');
                if (z === 'in') zoomCentre(STEP); else if (z === 'out') zoomCentre(1 / STEP); else resetZoom();
            });
        });
        var close = m.querySelector('.img-lightbox-close');
        if (close) close.addEventListener('click', window.closeImgModal);
        window.addEventListener('resize', function () { if (isOpen()) fit(); });
    });
    document.addEventListener('keydown', onKey);
})();
