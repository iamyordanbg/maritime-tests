// app/static/js/lighthouse-scene.js - loaded by layouts/user_sidebar.html, on the website and in the Windows program (css/app-pages.css).
// The faded lighthouse behind the pages with the side menu; its beam turns on computers and tablets, on phones it stands still. Same place of the lamp as on the first screen of the
// program (desktop/renderer/lighthouse.js): the lamp follows the photo for any window size.
(function () {
    const PHOTO = { w: 1552, h: 1013, lampX: 395, lampY: 285, focusX: 0.12, focusY: 0.5 };
    const base = new URL('../img/', document.currentScript.src);

    function add(parent, tag, cls, src) {
        const el = document.createElement(tag);
        el.className = cls;
        if (src) { el.alt = ''; el.decoding = 'sync'; el.src = new URL(src, base).href; }
        parent.appendChild(el);
        return el;
    }

    function build() {
        const scene = document.createElement('div');
        scene.className = 'page-scene';
        scene.setAttribute('aria-hidden', 'true');
        const photo = add(scene, 'img', 'lh-photo', 'lighthouse-program.webp');
        add(scene, 'div', 'lh-shade');
        let pivot = null;
        document.body.prepend(scene);

        function place() {
            const w = scene.clientWidth, h = scene.clientHeight;
            const s = Math.max(w / PHOTO.w, h / PHOTO.h);
            const x = -(PHOTO.w * s - w) * PHOTO.focusX, y = -(PHOTO.h * s - h) * PHOTO.focusY;
            photo.style.cssText = `width:${PHOTO.w * s}px;height:${PHOTO.h * s}px;left:${x}px;top:${y}px`;
            if (pivot) pivot.style.cssText = `left:${x + PHOTO.lampX * s}px;top:${y + PHOTO.lampY * s}px;transform:scale(${s})`;
        }
        function turn() {
            pivot = add(scene, 'div', 'lamp-pivot');
            // by the clock, so the beam goes on from page to page (the times of the animations: lighthouse-beam.css)
            const now = Date.now(), from = (ms) => `-${now % ms}ms`;
            add(pivot, 'div', 'lamp-glow').style.animationDelay = `${from(3000)}, ${from(8000)}`;
            add(pivot, 'div', 'flash').style.animationDelay = from(8000);
            add(pivot, 'img', 'beam', 'beam-asset.png').style.animationDelay = from(8000);
            place();
        }
        window.addEventListener('resize', place);
        const phone = window.matchMedia('(max-width: 767px)');
        if (!phone.matches || window.IN_PROGRAM) { turn(); return; }          // the program also in a narrow window
        place();
        phone.addEventListener('change', turn, { once: true });          // turned on its side; upright again: css/app-pages.css hides the beam
    }
    build();
}());
