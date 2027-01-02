// app/static/js/result-list.js
// The list of solved tests (#historyList): Home and the History page. Each row opens its review.
// data-limit = rows of one load; data-only-last = just the last one (Home).
const historyBox = document.getElementById('historyList');
let historyOffset = 0;
const HISTORY_KINDS = ['Mix', 'Mistakes', 'Simulator', 'Test'];   // colours live in dashboard.css (.dash-hist-kind--*)
let historyLoading = false, historyDone = false;
async function loadMoreHistory() {
    if (historyLoading || historyDone) return;
    historyLoading = true;
    const btn = document.getElementById('historyLoadMoreBtn');
    const spinner = document.getElementById('historyLoadingSpinner');
    if (btn) { btn.disabled = true; btn.textContent = t('Loading...'); }
    try {
        let data = window.FIRST_RESULTS;          // Home brings its row with the page (no "Loading..." that is replaced)
        window.FIRST_RESULTS = null;
        if (!data) data = await (await fetch(`/api/history?offset=${historyOffset}&limit=${historyBox.dataset.limit}`)).json();
        if (spinner) spinner.remove();
        data.items.forEach(r => {
            const div = document.createElement('a');
            div.href = `/result/${r.result_id}`;
            div.className = 'flex items-center justify-between p-3 hover:bg-[#1C2541]/20 transition dash-hist-row';
            // "All Mistakes · Mistakes": a run of All Mistakes and how it was solved
            const [base, way] = r.test_type.split(' · ');
            const kind = base === 'All Mistakes' ? 'Mistakes' : HISTORY_KINDS.includes(base) ? base : 'Test';
            const kindText = base === 'All Mistakes' ? t(base) + (way ? ' · ' + t(way) : '') : t(base.startsWith('Part ') ? base : kind);
            div.innerHTML = `
                <div class="dash-hist-main">
                <div class="dash-hist-line1">
                    <span data-on-click='[["copyResultRef","$event","$data:copy"]]' data-copy="#${r.display_seq}" title="${t('Click to copy')}" class="dash-hist-seq">#${r.display_seq}</span>
                    <p class="text-white truncate dash-hist-title">${r.title}</p>
                </div>
                    <div class="dash-hist-line2">
                        <span data-on-click='[["copyResultRef","$event","$data:copy"]]' data-copy="${r.taken_at}" title="${t('Click to copy')}" class="text-[9px] text-slate-500 dash-hist-date">${r.taken_at}</span>
                        <span data-on-click='[["copyResultRef","$event","$data:copy"]]' data-copy="${r.display_id}" title="${t('Click to copy')}" class="text-[9px] text-slate-500 dash-hist-did">${r.display_id}</span>
                        <span class="dash-hist-kind dash-hist-kind--${kind.toLowerCase()}${base === 'All Mistakes' ? ' dash-hist-kind--long' : ''}">${kindText}</span>
                    </div>
                </div>
                <div class="flex items-center gap-3 shrink-0">
                    <div class="text-right">
                        <span class="font-black text-sm dash-hist-pct ${r.passed ? 'text-emerald-400' : 'text-rose-400'}">${r.percent}%</span>
                        <p class="text-[9px] text-slate-500 dash-hist-score">${r.score}/${r.total}</p>
                    </div>
                    ${r.passed
                        ? '<span class="bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-1.5 py-0.5 rounded text-[9px] font-bold uppercase dash-hist-status">' + t('Passed') + '</span>'
                        : '<span class="bg-rose-500/10 text-rose-400 border border-rose-500/20 px-1.5 py-0.5 rounded text-[9px] font-bold uppercase dash-hist-status">' + t('Failed') + '</span>'}
                </div>`;
            if (historyBox.hasAttribute('data-review-locked')) div.addEventListener('click', e => { e.preventDefault(); openReviewLocked(); });          // js/history.js
            historyBox.appendChild(div);
        });
        historyOffset += data.items.length;
        if (!data.has_more || historyBox.hasAttribute('data-only-last')) {
            historyDone = true;
            if (btn) btn.style.display = 'none';
        } else {
            if (btn) { btn.disabled = false; btn.textContent = t('Load more'); btn.style.display = 'inline-block'; }
        }
    } catch (e) {
        if (btn) { btn.disabled = false; btn.textContent = t('Load more'); }
        const spinner = document.getElementById('historyLoadingSpinner');
        if (spinner) spinner.textContent = t('Could not load history.');
    } finally {
        historyLoading = false;
        watchHistoryEnd();
    }
}

// Phone: no "Load more" button - the next cards load when the end of the list scrolls into view.
const historyPhone = window.matchMedia('(max-width: 767px)');
let historyObserver = null;
function watchHistoryEnd() {
    const sentinel = document.querySelector('.dash-history-footer');
    if (!sentinel || historyDone || !historyPhone.matches || !('IntersectionObserver' in window)) return;
    if (!historyObserver) {
        historyObserver = new IntersectionObserver(entries => {
            if (entries.some(e => e.isIntersecting)) loadMoreHistory();
        }, { rootMargin: '300px 0px' });
    }
    historyObserver.unobserve(sentinel);   // re-observe so the callback fires again while the end is still on screen
    historyObserver.observe(sentinel);
}
if (historyBox) loadMoreHistory();
