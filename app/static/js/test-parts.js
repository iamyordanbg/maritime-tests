/*
 * test-parts.js - parts 1/5 ... 5/5 of a very large test on the dashboard test card (templates/user/_dash_testcard.html).
 * The tick next to the part buttons switches them on; a chosen part is added as ?part=N to the Test, Mix and Sim links
 * of the same card (Mistakes always covers the whole test). Nothing chosen = the whole test.
 * Handlers are wired by data-on-click (ui-actions.js).
 */
(function () {
    'use strict';

    function apply(root) {
        var on = root.dataset.on === '1';
        var sel = on ? root.dataset.sel : '';
        root.querySelectorAll('.dash-part-btn').forEach(function (b) {
            var picked = on && b.dataset.n === sel;
            b.disabled = !on;
            b.setAttribute('aria-pressed', picked ? 'true' : 'false');
            b.classList.toggle('is-picked', picked);
        });
        var tick = root.querySelector('.dash-parts-tick');
        tick.setAttribute('aria-checked', on ? 'true' : 'false');
        tick.classList.toggle('is-on', on);
        var ctl = root.closest('.dash-testrow-ctl');
        ctl.querySelectorAll('[data-part-link]').forEach(function (a) {
            var base = a.dataset.base;
            a.href = sel ? base + (base.indexOf('?') === -1 ? '?' : '&') + 'part=' + encodeURIComponent(sel) : base;
        });
    }

    window.toggleParts = function (tick) {
        var root = tick.closest('.dash-parts');
        root.dataset.on = root.dataset.on === '1' ? '0' : '1';
        if (root.dataset.on !== '1') root.dataset.sel = '';
        apply(root);
    };

    window.pickPart = function (btn) {
        var root = btn.closest('.dash-parts');
        if (root.dataset.on !== '1') return;
        root.dataset.sel = root.dataset.sel === btn.dataset.n ? '' : btn.dataset.n;
        apply(root);
    };

    // Coming back with the browser's Back button: start again with the tick off and the whole test.
    window.addEventListener('pageshow', function () {
        document.querySelectorAll('.dash-parts').forEach(function (root) {
            root.dataset.on = '0';
            root.dataset.sel = '';
            apply(root);
        });
    });
})();
