// app/static/js/tips.js - the small label of an object, one behaviour everywhere: website, admin and the Windows program (css/tips.css).
// Mouse: it comes after the pointer has stayed on the object for a second. A click before or after that means the user knows what it is:
// no label until the pointer has left the place. Phones and tablets: never on something that does an action (button, link, tick);
// only a text without an action (a name that is cut, "#8", "132/150") shows its label on a touch, for a few seconds.
// data-tip = beside the object; data-tip-below, data-test-name = under it; title (user pages) = under it, in place of the label of the browser.
(function () {
    const DELAY_MS = 1000, TOUCH_MS = 3000, GAP = 8;
    const WITH_TIP = '[data-test-name], [data-tip], [data-tip-below]';
    const WITH_TITLE = window.location.pathname.startsWith('/admin') ? WITH_TIP : `${WITH_TIP}, [title]:not(iframe)`;          // the admin code reads titles
    const ACTION = 'a, button, label, input, select, summary, [role="button"], [data-on-click]';
    let timer = null, tip = null, tipOf = null, over = null, quiet = null;

    function hide() {
        clearTimeout(timer);
        if (tip) tip.remove();
        tip = tipOf = null;
    }

    // while the pointer is on it the title is taken away, or the browser shows its own label too
    function leave() {
        hide();
        if (over && over.title) { if (!over.el.hasAttribute('title')) over.el.title = over.title; }
        over = null;
    }

    function show(target, title) {
        hide();
        if (!target.isConnected) return;
        const beside = target.hasAttribute('data-tip');
        const text = beside ? target.dataset.tip : target.dataset.testName || target.dataset.tipBelow || title;
        if (!text) return;
        tipOf = target;
        tip = document.createElement('div');
        tip.className = 'prefs-panel tip';          // the same surface as the settings panel: it follows the background of the test
        tip.setAttribute('role', 'tooltip');
        tip.textContent = text;
        (target.closest('[data-theme]') || document.body).appendChild(tip);
        const r = target.getBoundingClientRect();
        const left = beside ? r.right + GAP : r.left;
        let top = beside ? r.top + (r.height - tip.offsetHeight) / 2 : r.bottom + GAP;
        if (!beside && top + tip.offsetHeight + GAP > window.innerHeight) top = r.top - tip.offsetHeight - GAP;          // no room under it
        tip.style.left = `${Math.max(GAP, Math.min(left, window.innerWidth - tip.offsetWidth - GAP))}px`;
        tip.style.top = `${Math.max(GAP, Math.min(top, window.innerHeight - tip.offsetHeight - GAP))}px`;
    }

    const inside = (r, e) => e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;

    document.addEventListener('pointerover', function (e) {
        if (e.pointerType === 'touch' || !e.target.closest) return;
        const target = e.target.closest(WITH_TITLE);
        if (over && over.el === target) return;
        leave();
        if (quiet && inside(quiet, e)) return;          // clicked, and the pointer is still there (the object itself may be drawn again)
        quiet = null;
        if (!target) return;
        const title = target.getAttribute('title');
        over = { el: target, title };
        if (title) target.removeAttribute('title');
        timer = setTimeout(() => show(target, title), DELAY_MS);
    });
    document.documentElement.addEventListener('pointerleave', (e) => { if (e.pointerType !== 'touch') leave(); });

    document.addEventListener('pointerdown', function (e) {
        if (e.pointerType === 'touch') return;
        const target = over ? over.el : e.target.closest && e.target.closest(WITH_TITLE);
        hide();
        quiet = target ? target.getBoundingClientRect() : null;
    }, true);

    document.addEventListener('pointerup', function (e) {
        if (e.pointerType !== 'touch') return;
        const target = e.target.closest && e.target.closest(WITH_TIP), again = target && target === tipOf;
        hide();
        if (!target || again || target.matches(ACTION)) return;
        show(target);
        timer = setTimeout(hide, TOUCH_MS);
    });
    window.addEventListener('scroll', hide, true);
}());
