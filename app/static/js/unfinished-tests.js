// app/static/js/unfinished-tests.js - Home and All Mistakes: the tests that were started and not finished (kept by js/test-progress.js).
// The website: the button of the test itself (Test, a part of it, Simulator; Load, Mistakes) is filled as far as the user got and goes on from there; the page
// of the test asks "Continue / Start again". The Windows program, and a run that has no button of its own (Mistakes of one test): a row above the tests.
(async function () {
    const box = document.getElementById('unfinishedTests');
    const KINDS = { test: 'Test', mix: 'Mix', mistakes: 'Mistakes', simulator: 'Simulator' };
    const ADDRESS = { test: '', mix: '?shuffle=true', mistakes: '/mistakes', simulator: '/simulator',
        all_mistakes_test: '/all-mistakes', all_mistakes_mix: '/all-mistakes?order=mix', all_mistakes_wrong: '/all-mistakes?order=mistakes' };
    const isAll = (type) => type.startsWith('all_mistakes');
    const kindText = (type) => (!isAll(type) ? t(KINDS[type]) : t('All Mistakes') + (type === 'all_mistakes_wrong' ? ' · ' + t('Mistakes') : ''));
    window.fillParts = async () => { const r = await fetch('/test-progress').catch(() => null); if (r && r.ok) fillParts(await r.json()); };
    const res = await fetch('/test-progress').catch(() => null);
    const all = res && res.ok ? await res.json() : [];
    const items = all.filter(p => p.type in ADDRESS);
    if (!window.IN_PROGRAM) { fillButtons(items); fillParts(all); }
    const rows = window.IN_PROGRAM ? items : items.filter(p => p.type === 'mistakes');
    if (!box || !rows.length) return;
    const list = document.getElementById('unfinishedList');          // the time is UTC, as in the rows of the results
    rows.forEach(p => {
        const a = document.createElement('a');
        const path = `/test/${p.test_id}${ADDRESS[p.type]}`;
        const done = Object.keys(p.answers).length, all = p.question_ids.length;
        a.href = path + (path.includes('?') ? '&' : '?') + 'resume=1';
        a.className = 'dash-hist-row unf-row';
        a.innerHTML = `
            <p class="unf-title" data-tip-below="${escapeHtml(p.title)}">${escapeHtml(p.title)}</p>
            <div class="unf-meta">
                <span class="unf-date">${p.saved_at.replace(/^(\d+)-(\d+)-(\d+).*$/, '$3.$2.$1')}</span>
                <span class="dash-hist-kind dash-hist-kind--${isAll(p.type) ? 'mistakes' : p.type}">${kindText(p.type)}</span>
            </div>
            <span class="unf-count">${done}/${all}</span>
            <span class="dash-resume">${t('Continue')}</span>
            <i class="fa-solid fa-chevron-right unf-go" aria-hidden="true"></i>
            <div class="unf-line" aria-hidden="true"><i style="width:${100 * done / all}%"></i></div>`;
        // a touch on a name that is cut shows all of it (js/tips.js); anywhere else on the card the test goes on
        a.querySelector('.unf-title').addEventListener('click', (e) => {
            if (window.matchMedia('(hover: none)').matches && e.currentTarget.scrollWidth > e.currentTarget.clientWidth) e.preventDefault();
        });
        list.appendChild(a);
    });
    if (rows.length > 1) document.getElementById('unfinishedLabel').textContent = t('Unfinished tests');
    box.hidden = false;

    // the parts of a split test (js/test-split.js draws them again after a choice)
    function fillParts(parts) {
        parts.forEach(p => {
            const part = document.querySelector(`a.dash-part[data-kind="${p.type}"][href^="/test/${p.test_id}?"]`);
            if (!part) return;
            const done = Object.keys(p.answers).length, count = p.question_ids.length;
            part.classList.add('is-started');
            part.style.setProperty('--done', `${100 * done / count}%`);
            part.dataset.tipBelow = `${t('Continue')}: ${done}/${count}`;
            part.setAttribute('aria-label', `${t('Continue')}: ${part.textContent}, ${done}/${count}`);
        });
    }

    function fillButtons(all) {
        // Load of All Mistakes goes on with the run that was left last: by number or shuffled; so does Test with a Mix that was started before
        const plain = (path) => path.replace(/\?(order=mix|shuffle=true)$/, '');
        [...all].sort((a, b) => a.saved_at.localeCompare(b.saved_at)).forEach(p => {
            const path = `/test/${p.test_id}${ADDRESS[p.type]}`;
            const button = document.querySelector(`a.dash-action-btn[data-start="${plain(path)}"], a.dash-action-btn[href="${plain(path)}"]`);
            if (!button) return;
            const done = Object.keys(p.answers).length, count = p.question_ids.length;
            button.dataset.start = plain(path);
            button.href = path;
            button.classList.add('is-started');
            button.style.setProperty('--done', `${100 * done / count}%`);
            if (window.matchMedia('(hover: hover)').matches) button.dataset.tipBelow = `${t('Continue')}: ${kindText(p.type)}`;
            button.setAttribute('aria-label', `${t('Continue')}: ${kindText(p.type)}, ${done}/${count}`);
            button.innerHTML = `<i class="fa-solid fa-play" aria-hidden="true"></i><span class="dash-go-word">${t('Continue')}</span><span>${done}/${count}</span>`;
        });
    }
}());
// Back from the test: a page that the browser kept in memory is read again, with the new answers
window.addEventListener('pageshow', (e) => { if (e.persisted && !window.IN_PROGRAM) window.location.reload(); });
