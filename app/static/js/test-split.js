// app/static/js/test-split.js - the menu of the test, "Parts": on how many parts the test is solved and which one (services/test_split.py).
// A number only shows its parts; the test changes when a part (or "Whole") is pressed. What was answered here stays kept (js/test-progress.js).
(function () {
    const box = document.getElementById('partsMenu');
    const { testId: id, total, range, part, parts, solved } = box.dataset;
    const [least, most] = range.split('-').map(Number), here = Number(part), before = Number(parts);          // before: the last division, with its solved parts
    const done = solved ? solved.split(',').map(Number) : [];
    const counts = document.getElementById('partsCounts'), tiles = document.getElementById('partsTiles');
    const WHOLE = 1;

    async function open(n, which) {
        box.querySelectorAll('button').forEach(b => { b.disabled = true; });
        const res = await fetch(`/test/${id}/split`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ parts: n === WHOLE ? null : n }) }).catch(() => null);
        if (res && res.ok) { window.location.href = `/test/${id}${n === WHOLE ? '' : `?part=${which}`}`; return; }
        draw(n);
        document.getElementById('partsError').hidden = false;
    }

    // the same division as services/test_split.py start_of(): the bigger parts are first
    function rangeOf(n, which) {
        const size = Math.floor(total / n), more = total % n, from = (which - 1) * size + Math.min(which - 1, more);
        return `${from + 1}–<wbr>${from + size + (which <= more ? 1 : 0)}`;
    }

    function draw(n) {
        document.getElementById('partsError').hidden = true;
        counts.querySelectorAll('button').forEach(b => { b.disabled = false; b.setAttribute('aria-pressed', Number(b.dataset.n) === n); });
        tiles.hidden = n === WHOLE;
        tiles.style.setProperty('--m', n <= 4 ? n : n <= 6 ? 3 : 4);
        tiles.innerHTML = '';
        for (let i = 1; n !== WHOLE && i <= n; i++) {
            const b = document.createElement('button'), isDone = n === before && done.includes(i), isHere = here === i && n === before;
            b.type = 'button';
            b.disabled = isDone;
            b.classList.toggle('is-here', isHere);
            b.innerHTML = `${isDone ? `<i class="fa-solid fa-check" aria-label="${t('Solved')}"></i> ` : ''}${i}/${n}<small>${rangeOf(n, i)}</small>`;
            b.addEventListener('click', () => (isHere ? closePrefsPanel() : open(n, i)));
            tiles.appendChild(b);
        }
    }

    for (let n = WHOLE; n <= most; n++) {
        if (n > WHOLE && n < least) continue;
        const b = document.createElement('button');
        b.type = 'button';
        b.dataset.n = n;
        b.textContent = n === WHOLE ? t('Whole') : n;
        if (n !== WHOLE) b.setAttribute('aria-label', t('{n} parts').replace('{n}', n));
        b.addEventListener('click', () => (n === WHOLE && here ? open(WHOLE) : draw(n)));
        counts.appendChild(b);
    }
    const now = () => draw(here ? before : WHOLE);
    document.getElementById('simMenuBtn').addEventListener('click', now);          // opened again: how the test is solved now, not a number that was only looked at
    now();
}());
