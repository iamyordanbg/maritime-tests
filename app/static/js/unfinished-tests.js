// app/static/js/unfinished-tests.js - Home: the tests that were started and not finished, as rows like the results.
// A click goes on from the same question. The list: js/test-progress.js.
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
        a.className = 'flex items-center justify-between p-3 hover:bg-[#1C2541]/20 transition dash-hist-row';
        a.innerHTML = `
            <div class="dash-hist-main">
                <div class="dash-hist-line1"><p class="text-white truncate dash-hist-title">${escapeHtml(p.title)}</p></div>
                <div class="dash-hist-line2">
                    <span class="text-[9px] text-slate-500 dash-hist-date">${p.saved_at.replace(/^(\d+)-(\d+)-(\d+)T(\d+:\d+).*$/, '$3.$2.$1 $4')}</span>
                    <span class="dash-hist-kind dash-hist-kind--${isAll(p.type) ? 'mistakes dash-hist-kind--long' : p.type}">${kindText(p.type)}</span>
                </div>
            </div>
            <div class="flex items-center gap-3 shrink-0">
                <div class="text-right"><span class="font-black text-sm dash-hist-pct text-amber-400">${done}/${all}</span></div>
                <span class="dash-resume">${t('Continue')}</span>
            </div>`;
        list.appendChild(a);
    });
    if (items.length > 1) document.getElementById('unfinishedLabel').textContent = t('Unfinished tests');
    box.hidden = false;
}());
