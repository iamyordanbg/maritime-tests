// app/static/js/tips.js - on the pages with the side menu and while solving, on the website and in the Windows program (css/tips.css).
// A label next to what the pointer rests on: the name of the test on TEST / MIX / MISTAKES / SIM while solving (data-test-name, under it,
// a little later) and the e-mail of the account on the icon in the side menu (data-tip, beside it); data-tip-below: any other text, under it.
(function () {
    const NAME_DELAY_MS = 600, TIP_DELAY_MS = 100, GAP = 8;
    let timer = null, tip = null, tipOf = null, touched = false;

    function hide() {
        clearTimeout(timer);
        if (tip) tip.remove();
        tip = tipOf = null;
    }

    function show(target) {
        hide();
        tipOf = target;
        const beside = target.hasAttribute('data-tip');          // the others: under it
        tip = document.createElement('div');
        tip.className = 'prefs-panel tip';          // the same surface as the settings panel: it follows the background of the test
        tip.setAttribute('role', 'tooltip');
        tip.textContent = beside ? target.dataset.tip : target.dataset.testName || target.dataset.tipBelow;
        (target.closest('[data-theme]') || document.body).appendChild(tip);
        const r = target.getBoundingClientRect();
        const left = beside ? r.right + GAP : r.left, top = beside ? r.top + (r.height - tip.offsetHeight) / 2 : r.bottom + GAP;
        tip.style.left = `${Math.max(GAP, Math.min(left, window.innerWidth - tip.offsetWidth - GAP))}px`;
        tip.style.top = `${Math.max(GAP, Math.min(top, window.innerHeight - tip.offsetHeight - GAP))}px`;
    }

    const WITH_TIP = '[data-test-name], [data-tip], [data-tip-below]';

    // a phone has no pointer to rest: a touch shows the label, the next one anywhere hides it
    document.addEventListener('pointerdown', (e) => { touched = e.pointerType === 'touch'; });
    document.addEventListener('pointerup', function (e) {
        if (e.pointerType !== 'touch') return;
        const target = e.target.closest(WITH_TIP), again = target && target === tipOf;
        hide();
        if (target && !again) show(target);
    });

    document.addEventListener('mouseover', function (e) {
        const target = e.target.closest && e.target.closest(WITH_TIP);
        if (!target || tip || touched) return;
        clearTimeout(timer);
        timer = setTimeout(() => show(target), target.hasAttribute('data-test-name') ? NAME_DELAY_MS : TIP_DELAY_MS);
        target.addEventListener('mouseleave', hide, { once: true });
    });
    window.addEventListener('scroll', hide, true);
}());
