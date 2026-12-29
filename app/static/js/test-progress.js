// app/static/js/test-progress.js - only in the Windows program, on the pages where a test is solved (test.html, simulator.html).
// Every answer is remembered on this computer at once, so a test that was closed (by the user, a crash, a power cut) goes on from the same
// question. The program itself keeps it (/program-progress is answered by desktop/src/main/gateway.js, with and without internet).
(function () {
    const EVERY_MS = 10000;          // the time that passed is also kept between two answers
    const sim = !!window.SIMULATOR_DATA;
    const list = sim ? questions : allQuestions;
    const type = sim ? 'simulator' : window.TEST_DATA.testType;
    const address = `/program-progress?test=${testId}&type=${type}`;
    let lastIdx = 0, saved = '', earlier = 0, waiting = true;          // waiting: nothing is saved before the user chose "Continue" or "Start again"

    const finished = () => (sim ? examFinished : testSubmitted);
    const seconds = () => (sim ? secondsLeft : Math.round((Date.now() - startTime) / 1000) + earlier);

    function save(force) {
        const given = JSON.stringify(answers);
        if (waiting || finished() || given === '{}' || (!force && given === saved)) return;
        if (given !== saved) {          // the question that was just answered
            const before = JSON.parse(saved || '{}');
            const changed = list.findIndex(q => answers[q.id] !== undefined && answers[q.id] !== before[q.id]);
            if (changed !== -1) lastIdx = changed;
        }
        saved = given;
        fetch(address, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question_ids: list.map(q => q.id), answers, at: lastIdx, seconds: seconds(), shuffled: sim || window.TEST_DATA.isShuffleJs }),
        }).catch(() => {});
    }

    // where to go on: the first question without an answer after the last answered one
    function nextIdx(from) {
        const free = i => answers[list[i].id] === undefined;
        for (let i = from; i < list.length; i++) if (free(i)) return i;
        for (let i = 0; i < from; i++) if (free(i)) return i;
        return from;
    }

    // Test / Mix / Mistakes: the questions come into the page in parts, each part gets its given answers when it is there
    function paint(from, to) {
        for (let i = from; i < to; i++) {
            const id = list[i].id;
            if (answers[id] === undefined) continue;
            const radio = document.querySelector(`#lbl_${id}_${answers[id]} input`);
            if (radio) radio.checked = true;
            highlightSelected(id, answers[id]);
            if (revealOn()) revealQuestion(id);
        }
    }

    function restore(p) {
        const known = new Set(list.map(q => String(q.id)));
        Object.keys(p.answers).forEach(id => { if (known.has(id)) answers[id] = p.answers[id]; });
        saved = JSON.stringify(answers);
        lastIdx = Math.min(p.at, list.length - 1);
        const go = nextIdx(lastIdx);
        if (sim) {
            secondsLeft = p.seconds;
            updateTimerDisplay();
            renderQuestion(go);
            if (everyQuestionAnswered()) onAllAnswered();
            return;
        }
        earlier = window.EARLIER_SECONDS = p.seconds;
        const addQuestions = window.renderUpTo;
        window.renderUpTo = function (last) { const from = nextRenderIdx; addQuestions(last); paint(from, nextRenderIdx); };
        paint(0, nextRenderIdx);
        window.renderUpTo(go + 5);          // with something under it, so the question can stand in the middle of the screen
        updateProgress();
        if (isSingle()) showSingle(go);
        else document.getElementById('qbox_' + go).scrollIntoView({ block: 'center' });
    }

    window.resumeTest = function () {
        const url = new URL(window.location.href);
        url.searchParams.set('resume', '1');
        window.location.replace(url.href);
    };
    window.restartTest = function () { fetch(address, { method: 'DELETE' }).finally(() => window.location.reload()); };

    /** The same test with other questions (js/choose-questions.js): the kept ones in their order with their answers, then the new ones. */
    window.goOnWith = async function (ids) {
        const url = new URL(window.location.href);
        const had = list.map(q => q.id).filter(id => ids.includes(id));
        const order = window.TEST_DATA.isShuffleJs ? had.concat(ids.filter(id => !had.includes(id))) : ids;
        const given = Object.fromEntries(had.filter(id => answers[id] !== undefined).map(id => [id, answers[id]]));
        const goesOn = Object.keys(given).length > 0;
        waiting = true;          // this page saves nothing more
        await fetch(address, goesOn ? {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question_ids: order, answers: given, at: Math.max(0, order.indexOf(list[lastIdx].id)), seconds: seconds(), shuffled: window.TEST_DATA.isShuffleJs }),
        } : { method: 'DELETE' });
        if (goesOn) url.searchParams.set('resume', '1'); else url.searchParams.delete('resume');
        window.location.replace(url.href);
    };

    async function start() {
        const res = await fetch(address);
        const p = res.ok ? await res.json() : null;
        const resuming = new URLSearchParams(window.location.search).has('resume');
        if (p && !resuming) {
            document.getElementById('resumeCount').textContent = t('Answered: {a} of {n} questions').replace('{a}', Object.keys(p.answers).length).replace('{n}', p.question_ids.length);
            document.getElementById('resumeModal').style.display = 'block';
            return;
        }
        if (p) restore(p);
        waiting = false;
        save();
    }
    start().catch(() => { waiting = false; });

    // radio buttons fire "change", the simulator's answers are buttons, the keys work too: look right after each of them
    ['change', 'click', 'keyup'].forEach(e => document.addEventListener(e, () => setTimeout(save, 0)));
    const timer = setInterval(function () {
        if (!finished()) { save(true); return; }
        clearInterval(timer);
        fetch(address, { method: 'DELETE' }).catch(() => {});
    }, EVERY_MS);
}());
