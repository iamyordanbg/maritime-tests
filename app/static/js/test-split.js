// app/static/js/test-split.js - Home: a test is split into parts (the wheel on its card; routes/test_split.py, services/test_split.py).
// The wheel opens the choice: how many parts x how many questions, under Test and Simulator (phone: beside a circle); on a computer the parts
// are seen pale under the scale (css/test-split.css shows the one that fits). "Choose" puts the real parts in their place and the whole Test sleeps until the arrow brings it back. The parts themselves: user/_test_parts.html.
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

    // computer: the parts as they will be, pale, in the place where the real ones come (the same look: user/_test_parts.html)
    function preview(n, solved) {
        return `<div class="dash-parts" style="--n:${n};--m:${n <= 4 ? n : n <= 6 ? 3 : 4}" aria-hidden="true">${Array.from({ length: n }, (_, i) => `<span class="dash-part ${solved.includes(i + 1) ? 'is-solved' : 'is-preview'}">${i + 1}/${n}</span>`).join('')}</div>`;
    }

    function choice(btn) {
        const [least, most] = btn.dataset.range.split('-').map(Number), before = Number(btn.dataset.parts);
        const solvedBefore = btn.dataset.solved ? btn.dataset.solved.split(',').map(Number) : [];
        let n = before || least;
        const box = boxOf(btn);
        box.innerHTML = `
            <div class="dash-split-view"></div>
            <div class="dash-split-side">
                <div class="dash-split-count">
                    <button type="button" data-step="-1" aria-label="${t('Fewer parts')}"><i class="fa-solid fa-minus" aria-hidden="true"></i></button>
                    <b role="status"></b>
                    <button type="button" data-step="1" aria-label="${t('More parts')}"><i class="fa-solid fa-plus" aria-hidden="true"></i></button>
                </div>
                <button type="button" class="dash-split-go">${t('Choose')}</button>
                <p class="dash-split-error" role="alert" hidden>${t('Could not split the test. Please try again.')}</p>
            </div>`;
        const find = (s) => box.querySelector(s);
        const draw = () => {
            const solved = n === before ? solvedBefore : [];          // the same division goes on from where it was left
            const size = Math.ceil(Number(btn.dataset.total) / n);
            find('.dash-split-view').innerHTML = circle(n, solved) + preview(n, solved);
            find('.dash-split-count b').innerHTML = `${n} <i>×</i> ${size}`;
            find('.dash-split-count b').setAttribute('aria-label', `${t('{n} parts').replace('{n}', n)}, ${t('{n} questions').replace('{n}', size)}`);
            find('[data-step="-1"]').disabled = n <= least;
            find('[data-step="1"]').disabled = n >= most;
        };
        box.querySelectorAll('[data-step]').forEach(b => b.addEventListener('click', () => { n = Math.max(least, Math.min(most, n + Number(b.dataset.step))); draw(); }));
        find('.dash-split-go').addEventListener('click', async () => {
            find('.dash-split-go').disabled = true;
            const answer = await send(btn, n);
            if (!answer) {
                find('.dash-split-go').disabled = false;
                find('.dash-split-error').hidden = false;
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

    window.wholeTest = (el) => window.toggleSplit(cardOf(el).querySelector('.dash-split-btn'));          // "Whole test" under the two buttons: the same as the arrow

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
