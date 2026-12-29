// app/static/js/lighthouse-scene.js - loaded by layouts/user_sidebar.html, on the website and in the Windows program (css/app-pages.css).
// The faded lighthouse with its turning beam behind the pages with the side menu. Same place of the lamp as on the first screen of the
// program (desktop/renderer/lighthouse.js): the lamp follows the photo for any window size.
(function () {
    const PHOTO = { w: 1552, h: 1013, lampX: 395, lampY: 285, focusX: 0.12, focusY: 0.5 };
    const base = new URL('../img/', document.currentScript.src);

    function add(parent, tag, cls, src) {
        const el = document.createElement(tag);
        el.className = cls;
        if (src) { el.alt = ''; el.src = new URL(src, base).href; }
        parent.appendChild(el);
        return el;
    }

    function build() {
        const phone = window.matchMedia('(max-width: 767px)');
        if (phone.matches && !window.IN_PROGRAM) {          // phones have no lighthouse behind the pages: its pictures are not loaded either
            phone.addEventListener('change', build, { once: true });          // a tablet that was turned
            return;
        }
        const scene = document.createElement('div');
        scene.className = 'page-scene';
        scene.setAttribute('aria-hidden', 'true');
        const photo = add(scene, 'img', 'lh-photo', 'lighthouse-program.webp');
        add(scene, 'div', 'lh-shade');
        const pivot = add(scene, 'div', 'lamp-pivot');
        add(pivot, 'div', 'lamp-glow');
        add(pivot, 'div', 'flash');
        add(pivot, 'img', 'beam', 'beam-asset.png');
        document.body.prepend(scene);

        function place() {
            const w = scene.clientWidth, h = scene.clientHeight;
            const s = Math.max(w / PHOTO.w, h / PHOTO.h);
            const x = -(PHOTO.w * s - w) * PHOTO.focusX, y = -(PHOTO.h * s - h) * PHOTO.focusY;
            photo.style.cssText = `width:${PHOTO.w * s}px;left:${x}px;top:${y}px`;
            pivot.style.cssText = `left:${x + PHOTO.lampX * s}px;top:${y + PHOTO.lampY * s}px;transform:scale(${s})`;
        }
        window.addEventListener('resize', place);
        place();
    }
    build();
}());
