// app/static/js/test-split.js - Home: a test is split into parts (the wheel on its card; routes/test_split.py, services/test_split.py).
// The wheel opens the choice (computer: a row with a strip, phone: a circle; css/test-split.css shows the one that fits). "Choose" puts the
// parts in its place and the whole Test sleeps until the arrow brings it back. The parts themselves: user/_test_parts.html.
(function () {
    const FULL = 2 * Math.PI, CENTRE = 70, RADIUS = 67;          // the circle, viewBox 140 x 140
    const cardOf = (btn) => btn.closest('.dash-testrow');
    const boxOf = (btn) => cardOf(btn).querySelector('.dash-split');

    async function send(btn, parts) {
        const res = await fetch(`/test/${btn.dataset.testId}/split`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ parts }) }).catch(() => null);
        return res && res.ok ? res.json() : null;
    }

    // the card as it is now: with its parts, with the open choice, or whole
    function look(btn, { split = false, open = false }) {
        const label = split ? t('Whole test again') : t('Split the test into parts');
        btn.classList.toggle('is-split', split);
        btn.classList.toggle('is-open', open);
        btn.setAttribute('aria-expanded', open);
        btn.setAttribute('aria-label', label);
        btn.dataset.tipBelow = label;
        btn.querySelector('i').className = `fa-solid ${split ? 'fa-rotate-left' : 'fa-gear'}`;
        const whole = cardOf(btn).querySelector('.dash-action-btn.blue');
        whole.classList.toggle('is-asleep', split);
        if (split) { whole.setAttribute('aria-disabled', 'true'); whole.tabIndex = -1; } else { whole.removeAttribute('aria-disabled'); whole.removeAttribute('tabindex'); }
    }

    function point(part, r) { return [CENTRE + r * Math.sin(part * FULL), CENTRE - r * Math.cos(part * FULL)].map(x => x.toFixed(2)); }

    function circle(n, solved) {
        const slices = Array.from({ length: n }, (_, i) => {
            const [x, y] = point(i / n, RADIUS), [u, v] = point((i + 1) / n, RADIUS), [a, b] = point((i + 0.5) / n, n > 5 ? 48 : 42);
            return `<g${solved.includes(i + 1) ? ' class="is-solved"' : ''}><path d="M${CENTRE} ${CENTRE}L${x} ${y}A${RADIUS} ${RADIUS} 0 0 1 ${u} ${v}Z"/><text x="${a}" y="${b}" dy="0.35em">${i + 1}/${n}</text></g>`;
        });
        return `<svg class="dash-split-circle${n > 5 ? ' many' : ''}" viewBox="0 0 140 140" aria-hidden="true">${slices.join('')}</svg>`;
    }

    function strip(n, solved) {
        return `<div class="dash-split-strip" aria-hidden="true">${Array.from({ length: n }, (_, i) => `<span${solved.includes(i + 1) ? ' class="is-solved"' : ''}>${i + 1}/${n}</span>`).join('')}</div>`;
    }

    function choice(btn) {
        const [least, most] = btn.dataset.range.split('-').map(Number), before = Number(btn.dataset.parts);
        const solvedBefore = btn.dataset.solved ? btn.dataset.solved.split(',').map(Number) : [];
        let n = before || least;
        const box = boxOf(btn);
        box.innerHTML = `
            <div class="dash-split-choice">
                <div class="dash-split-view"></div>
                <div class="dash-split-count">
                    <button type="button" data-step="-1" aria-label="${t('Fewer parts')}"><i class="fa-solid fa-minus" aria-hidden="true"></i></button>
                    <b aria-live="polite"></b>
                    <button type="button" data-step="1" aria-label="${t('More parts')}"><i class="fa-solid fa-plus" aria-hidden="true"></i></button>
                </div>
                <p class="dash-split-size"></p>
                <button type="button" class="dash-split-go">${t('Choose')}</button>
            </div>`;
        const find = (s) => box.querySelector(s);
        const draw = () => {
            const solved = n === before ? solvedBefore : [];          // the same division goes on from where it was left
            find('.dash-split-view').innerHTML = circle(n, solved) + strip(n, solved);
            find('.dash-split-count b').textContent = t('{n} parts').replace('{n}', n);
            find('.dash-split-size').textContent = t('{n} questions').replace('{n}', Math.ceil(Number(btn.dataset.total) / n));
            find('[data-step="-1"]').disabled = n <= least;
            find('[data-step="1"]').disabled = n >= most;
        };
        box.querySelectorAll('[data-step]').forEach(b => b.addEventListener('click', () => { n = Math.max(least, Math.min(most, n + Number(b.dataset.step))); draw(); }));
        find('.dash-split-go').addEventListener('click', async (e) => {
            e.currentTarget.disabled = true;
            const answer = await send(btn, n);
            if (!answer) {
                find('.dash-split-go').disabled = false;
                find('.dash-split-size').textContent = t('Could not split the test. Please try again.');
                return;
            }
            btn.dataset.solved = n === before ? btn.dataset.solved : '';
            btn.dataset.parts = n;
            box.innerHTML = answer.html;
            look(btn, { split: true });
            window.fillParts();          // js/unfinished-tests.js: the parts that were started
        });
        draw();
    }

    window.toggleSplit = async function (btn) {
        if (btn.classList.contains('is-split')) {
            btn.disabled = true;
            const answer = await send(btn, null);
            btn.disabled = false;
            if (!answer) return;
            boxOf(btn).innerHTML = '';
            look(btn, {});
            return;
        }
        const open = !btn.classList.contains('is-open');
        document.querySelectorAll('.dash-split-btn.is-open').forEach(other => { boxOf(other).innerHTML = ''; look(other, {}); });          // one choice at a time
        if (!open) return;
        look(btn, { open: true });
        choice(btn);
    };
}());
