/*
 * test-parts.js - a very large test in parts, on the dashboard test card (templates/user/_dash_testcard.html).
 *
 * Stages of the control above the Test / Mix / Mistakes / Sim buttons:
 *   custom - one "Custom" button;
 *   split  - into how many parts: 1/2 ... 1/6 (data-splits), with a small x that goes back to "Custom";
 *   parts  - the parts of that split (1/3, 2/3, 3/3 ...). A small tick at the far right of the row switches them on (they are faint and
 *            inactive until it is ticked); a small x goes back to "Custom". The part chosen is added as ?part=N&of=K to the Test and Mix
 *            link of the same card (Sim and Mistakes always cover the whole test). No part chosen = the whole test.
 * Handlers are wired by data-on-click (ui-actions.js); the buttons of the row are built here.
 */
(function () {
    'use strict';

    function el(tag, cls, text) {
        var e = document.createElement(tag);
        if (cls) e.className = cls;
        if (text) e.textContent = text;
        return e;
    }

    function button(label, handler, data, cls) {
        var b = el('button', 'dash-action-btn slate ' + cls, label);
        b.type = 'button';
        b.setAttribute('data-on-click', '[["' + handler + '","$this"]]');
        Object.keys(data).forEach(function (k) { b.dataset[k] = data[k]; });
        return b;
    }

    // A small control in the gutter at the right of the row: the tick (on / off) or the x (back to "Custom").
    function slotButton(root, kind) {
        var b = el('button', 'dash-parts-ctl dash-parts-ctl--' + kind);
        b.type = 'button';
        var box = el('span', kind === 'tick' ? 'dash-parts-box' : 'dash-parts-x', kind === 'tick' ? '' : '×');
        b.appendChild(box);
        if (kind === 'tick') {
            b.setAttribute('role', 'checkbox');
            b.setAttribute('aria-label', root.dataset.labelTick);
            b.title = root.dataset.labelTick;
            b.setAttribute('data-on-click', '[["toggleParts","$this"]]');
        } else {
            b.setAttribute('aria-label', root.dataset.labelReset);
            b.title = root.dataset.labelReset;
            b.setAttribute('data-on-click', '[["partsCustom","$this"]]');
        }
        return b;
    }

    function setLinks(root) {
        var on = root.dataset.on === '1';
        var part = on ? root.dataset.sel : '';
        var of = root.dataset.of;
        var ctl = root.closest('.dash-testrow-ctl');
        ctl.querySelectorAll('[data-part-link]').forEach(function (a) {
            var base = a.dataset.base;
            a.href = part ? base + (base.indexOf('?') === -1 ? '?' : '&') + 'part=' + encodeURIComponent(part) + '&of=' + encodeURIComponent(of) : base;
        });
    }

    function render(root) {
        var stage = root.dataset.stage;
        var custom = root.querySelector('.dash-parts-custom');
        var row = root.querySelector('.dash-parts-row');
        custom.hidden = stage !== 'custom';
        row.hidden = stage === 'custom';
        row.textContent = '';
        row.classList.remove('has-pick');
        if (stage === 'split') {
            var splits = root.dataset.splits.split(',');
            row.style.setProperty('--n', splits.length);
            splits.forEach(function (n) {
                row.appendChild(button('1/' + n, 'pickSplit', { of: n }, 'dash-part-btn is-live'));
            });
            row.appendChild(slotButton(root, 'x'));
        } else if (stage === 'parts') {
            var of = Number(root.dataset.of), on = root.dataset.on === '1';
            row.style.setProperty('--n', of);
            row.classList.toggle('has-pick', on && !!root.dataset.sel);   // a part is chosen: it stays clear, the others go back to the faint look
            for (var i = 1; i <= of; i++) {
                var b = button(i + '/' + of, 'pickPart', { n: String(i) }, 'dash-part-btn');
                var picked = on && root.dataset.sel === String(i);
                b.disabled = !on;
                b.classList.toggle('is-picked', picked);
                b.setAttribute('aria-pressed', picked ? 'true' : 'false');
                b.setAttribute('aria-label', root.dataset.labelPart + ' ' + i + '/' + of);
                row.appendChild(b);
            }
            var tick = slotButton(root, 'tick');
            tick.setAttribute('aria-checked', on ? 'true' : 'false');
            tick.classList.toggle('is-on', on);
            row.appendChild(tick);
            row.appendChild(slotButton(root, 'x'));
        }
        setLinks(root);
    }

    function reset(root) {
        root.dataset.stage = 'custom';
        root.dataset.on = '0';
        root.dataset.of = '';
        root.dataset.sel = '';
        render(root);
    }

    // The tooltip "Parts apply to Test and Mix only." shows on hover (CSS, mouse devices); on a touch screen one tap on "Custom" shows it
    // for a few seconds (it also goes away with the next tap anywhere else).
    var tipTimer = null;
    function showTip(root) {
        if (!window.matchMedia('(hover: none)').matches) return;
        root.classList.add('show-tip');
        clearTimeout(tipTimer);
        tipTimer = setTimeout(function () { root.classList.remove('show-tip'); }, 3500);
    }

    document.addEventListener('click', function (e) {
        document.querySelectorAll('.dash-parts.show-tip').forEach(function (root) {
            if (!root.contains(e.target)) root.classList.remove('show-tip');
        });
    });

    window.partsCustom = function (btn) {
        var root = btn.closest('.dash-parts');
        if (root.dataset.stage === 'custom') {
            root.dataset.stage = 'split';
            render(root);
            showTip(root);
        } else {
            reset(root);        // the x: back to "Custom" and the whole test
        }
    };

    window.pickSplit = function (btn) {
        var root = btn.closest('.dash-parts');
        root.classList.remove('show-tip');          // the message belongs to "Custom" only
        root.dataset.stage = 'parts';
        root.dataset.of = btn.dataset.of;
        root.dataset.on = '0';
        root.dataset.sel = '';
        render(root);
    };

    window.toggleParts = function (tick) {
        var root = tick.closest('.dash-parts');
        root.dataset.on = root.dataset.on === '1' ? '0' : '1';
        if (root.dataset.on !== '1') root.dataset.sel = '';
        render(root);
    };

    window.pickPart = function (btn) {
        var root = btn.closest('.dash-parts');
        if (root.dataset.on !== '1') return;
        root.dataset.sel = root.dataset.sel === btn.dataset.n ? '' : btn.dataset.n;
        render(root);
    };

    // Coming back with the browser's Back button: start again with "Custom" and the whole test.
    window.addEventListener('pageshow', function () {
        document.querySelectorAll('.dash-parts').forEach(reset);
    });
})();
