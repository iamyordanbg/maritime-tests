// app/static/js/unfinished-tests.js - Home: the tests that were started and not finished, as rows like the results.
// A click goes on from the same question. The list: js/test-progress.js. Computers and tablets: date and button; phones: a thin line, how far it is.
(async function () {
    const box = document.getElementById('unfinishedTests');
    if (!box) return;
    const KINDS = { test: 'Test', mix: 'Mix', mistakes: 'Mistakes', simulator: 'Simulator' };
    const ADDRESS = { test: '', mix: '?shuffle=true', mistakes: '/mistakes', simulator: '/simulator',
        all_mistakes_test: '/all-mistakes', all_mistakes_mix: '/all-mistakes?order=mix', all_mistakes_wrong: '/all-mistakes?order=mistakes' };
    const isAll = (type) => type.startsWith('all_mistakes');
    const kindText = (type) => (!isAll(type) ? t(KINDS[type]) : t('All Mistakes') + (type === 'all_mistakes_wrong' ? ' · ' + t('Mistakes') : ''));
    const res = await fetch('/test-progress').catch(() => null);
    const items = res && res.ok ? await res.json() : [];
    if (!items.length) return;
    const list = document.getElementById('unfinishedList');          // the time is UTC, as in the rows of the results
    items.forEach(p => {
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
    if (items.length > 1) document.getElementById('unfinishedLabel').textContent = t('Unfinished tests');
    box.hidden = false;
}());
