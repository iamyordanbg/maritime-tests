// app/static/js/choose-questions.js - only in the Windows program, while All Mistakes is solved: the tick "Choose questions" in the header.
// With it every question has a switch: on = it is asked, off = it is not (now and in the next runs). The ones that were switched off before
// come into the page too, so they can be switched on again. Without the tick only the questions that are asked are in the page.
(function () {
    const choice = window.MISTAKES_CHOICE;          // {order: ids, off: ids, hidden: the questions that are off and not in the page}
    const tick = document.getElementById('amChoose');
    const container = document.getElementById('questionsContainer');
    const known = new Map(allQuestions.concat(choice.hidden).map(q => [q.id, q]));
    const taken = {};          // answers of questions switched off now: they come back with the question
    choice.off.forEach(id => leftOut.add(id));
    tick.checked = false;          // the browser may remember it after a reload

    window.questionTools = function (q) {
        if (!tick.checked) return '';
        const off = leftOut.has(q.id), last = !off && askedQuestions().length === 1;
        return `<div class="am-qtools"><button type="button" class="am-switch js-choose" data-id="${q.id}" aria-pressed="${off}"${last ? ' disabled' : ''}
            title="${t(last ? 'At least one question has to stay.' : off ? 'This question is not asked. Click to bring it back.' : 'This question is asked. Click to leave it out.')}"
            aria-label="${t('Use this question when solving All Mistakes')}"><span class="am-switch-track"><span class="am-switch-thumb"></span></span></button></div>`;
    };

    // "#8" beside ALL MISTAKES: how many questions there are in all, only while some of them are switched off (the counter has the others)
    function showTotal() {
        const el = document.getElementById('amTotal');
        el.textContent = '#' + choice.order.length;
        el.style.display = leftOut.size ? '' : 'none';
    }

    function drawSwitches() {
        container.querySelectorAll('.js-choose').forEach(b => { b.parentElement.outerHTML = questionTools(known.get(Number(b.dataset.id))); });
    }

    function here() { return isSingle() ? singleIdx : getCurrentTopQuestionIndex(); }

    // all of them, each in its place; Mix keeps its own order, with the switched off ones at the end
    function everyQuestion() {
        if (!isShuffleJs) return choice.order.map(id => known.get(id));
        const shown = new Set(allQuestions.map(q => q.id));
        return allQuestions.concat(choice.order.filter(id => !shown.has(id)).map(id => known.get(id)));
    }

    tick.addEventListener('change', function () {
        if (!askedQuestions().length) { tick.checked = true; return; }          // nothing to solve before one is switched on
        const at = here(), current = allQuestions[at];
        const list = tick.checked ? everyQuestion() : askedQuestions();
        let idx = list.indexOf(current);
        if (idx === -1) idx = Math.min(allQuestions.slice(0, at).filter(q => list.includes(q)).length, list.length - 1);          // it was switched off: the next one
        replaceQuestions(list, idx);
    });

    function set(id, off) {
        if (off) {
            leftOut.add(id);
            if (answers[id] !== undefined) { taken[id] = answers[id]; delete answers[id]; }
        } else {
            leftOut.delete(id);
            if (taken[id] !== undefined) {
                const i = allQuestions.indexOf(known.get(id));
                answers[id] = taken[id];
                delete taken[id];
                paintAnswers(i, i + 1);
            }
        }
        drawSwitches();
        showTotal();
        updateProgress();
    }

    container.addEventListener('click', async function (e) {
        const btn = e.target.closest('.js-choose');
        if (!btn || btn.disabled || testSubmitted) return;
        const id = Number(btn.dataset.id), off = !leftOut.has(id);
        set(id, off);
        const res = await fetch(`/all-mistakes/${testId}/exclude`, {
            method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
            body: JSON.stringify({ question_id: id, excluded: off }),
        }).catch(() => null);
        if (!res || !res.ok) { set(id, !off); return; }          // not saved: the switch goes back
        keepProgress();
    });

    showTotal();
    if (!askedQuestions().length) { tick.checked = true; replaceQuestions(everyQuestion(), 0); }          // everything was switched off before
}());
