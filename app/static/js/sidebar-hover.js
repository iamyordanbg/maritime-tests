// app/static/js/sidebar-hover.js
// Side menu (user + admin) on devices with a mouse: it is always collapsed to the icons and opens, over the page, while the pointer is on it.
// Touch devices keep the old behaviour (toggle button, remembered state) - see user_sidebar.js / admin_sidebar.js.
(function () {
    const MOUSE = '(hover: hover) and (pointer: fine)';
    const OPEN_DELAY = 150, CLOSE_DELAY = 300;
    if (!window.matchMedia(MOUSE).matches) return;

    const user = document.getElementById('userSidebar');
    const admin = document.getElementById('adminSidebar');
    const el = user || admin;
    if (!el) return;

    // The one place that knows how each menu marks its collapsed state.
    const setCollapsed = user
        ? v => el.setAttribute('data-collapsed', v ? 'true' : 'false')
        : v => el.classList.toggle('collapsed', v);
    const cookie = user ? 'sidebarCollapsed' : 'adminSidebarCollapsed';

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
