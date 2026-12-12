// app/static/js/sidebar-hover.js
// Admin side menu on devices with a mouse: it is always collapsed to the icons and opens, over the page, while the pointer is on it.
// (The user menu does not hover: it opens by a click on the lighthouse and pushes the page - see user_sidebar.js.)
// Touch devices keep the old behaviour (toggle button, remembered state) - see admin_sidebar.js.
(function () {
    const MOUSE = '(hover: hover) and (pointer: fine)';
    const OPEN_DELAY = 150, CLOSE_DELAY = 300;
    if (!window.matchMedia(MOUSE).matches) return;

    const el = document.getElementById('adminSidebar');
    if (!el) return;

    const setCollapsed = v => el.classList.toggle('collapsed', v);
    const cookie = 'adminSidebarCollapsed';

    setCollapsed(true);                                                     // the server may have rendered it open (old saved state)
    document.cookie = cookie + '=true;path=/;max-age=31536000';             // so the next page is rendered collapsed right away

    let openTimer = 0, closeTimer = 0;
    function expand() {
        const w0 = el.offsetWidth;
        setCollapsed(false);
        el.classList.add('sb-hover');
        el.style.marginRight = -(el.offsetWidth - w0) + 'px';               // the page keeps its place: the menu opens over it
    }
    function collapse() {
        setCollapsed(true);
        el.classList.remove('sb-hover');
        el.style.marginRight = '';
    }
    el.addEventListener('mouseenter', () => { clearTimeout(closeTimer); openTimer = setTimeout(expand, OPEN_DELAY); });
    el.addEventListener('mouseleave', () => { clearTimeout(openTimer); closeTimer = setTimeout(collapse, CLOSE_DELAY); });
})();
