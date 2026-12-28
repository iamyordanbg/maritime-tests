// app/static/js/unfinished-tests.js - Home of the Windows program: the tests that were started and not finished, as rows like the results.
// A click goes on from the same question. The list is kept by the program on this computer (desktop/src/core/service.js).
(async function () {
    const box = document.getElementById('unfinishedTests');
    if (!box) return;
    const KINDS = { test: 'Test', mix: 'Mix', mistakes: 'Mistakes', simulator: 'Simulator' };
    const ADDRESS = { test: '', mix: '?shuffle=true', mistakes: '/mistakes', simulator: '/simulator',
        all_mistakes_test: '/all-mistakes', all_mistakes_mix: '/all-mistakes?order=mix', all_mistakes_wrong: '/all-mistakes?order=mistakes' };
    const WAY = { all_mistakes_test: 'Test', all_mistakes_mix: 'Mix', all_mistakes_wrong: 'Mistakes' };
    const res = await fetch('/program-progress').catch(() => null);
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
                    <span class="dash-hist-kind dash-hist-kind--${WAY[p.type] ? 'mistakes dash-hist-kind--long' : p.type}">${WAY[p.type] ? t('All Mistakes') + ' · ' + t(WAY[p.type]) : t(KINDS[p.type])}</span>
                </div>
            </div>
            <div class="flex items-center gap-3 shrink-0">
                <div class="text-right"><span class="font-black text-sm dash-hist-pct text-amber-400">${done}/${all}</span></div>
                <span class="program-resume">${t('Continue')}</span>
            </div>`;
        list.appendChild(a);
    });
    if (items.length > 1) document.getElementById('unfinishedLabel').textContent = t('Unfinished tests');
    box.hidden = false;
}());
