// Settings pop-up on phones: swipe left / right to go to the next / previous page (the tabs along the top).
// showSTab() and S_TABS come from sidebar.js; the slide-in animation is in css/settings-modal.css.
(function () {
    const area = document.querySelector('#settingsModal .sm-rightcol');
    if (!area) return;
    const phone = window.matchMedia('(max-width: 767px), (max-height: 500px)');
    const MIN_X = 60;          // px: shorter movements are taps or scrolling
    let start = null;

    area.addEventListener('touchstart', e => {
        const field = e.target.closest('input, textarea');
        start = null;
        // one finger only; in the field being typed in, dragging moves the cursor
        if (!phone.matches || e.touches.length !== 1 || (field && field === document.activeElement)) return;
        start = { x: e.touches[0].clientX, y: e.touches[0].clientY };
    }, { passive: true });
    area.addEventListener('touchmove', e => { if (e.touches.length !== 1) start = null; }, { passive: true });
    area.addEventListener('touchcancel', () => { start = null; });
    area.addEventListener('touchend', e => {
        if (!start) return;
        const dx = e.changedTouches[0].clientX - start.x;
        const dy = e.changedTouches[0].clientY - start.y;
        start = null;
        if (Math.abs(dx) < MIN_X || Math.abs(dx) < Math.abs(dy) * 1.5) return;
        const current = S_TABS.findIndex(t => document.getElementById('stab-' + t).classList.contains('active'));
        const next = S_TABS[current + (dx < 0 ? 1 : -1)];       // no wrap-around at the two ends
        if (!next) return;
        showSTab(next);
        document.getElementById('rightScrollArea').scrollTop = 0;
        const page = document.getElementById('stab-content-' + next);
        page.classList.remove('sm-slide-next', 'sm-slide-prev');
        void page.offsetWidth;                                   // restart the animation
        page.classList.add(dx < 0 ? 'sm-slide-next' : 'sm-slide-prev');
    });
})();
