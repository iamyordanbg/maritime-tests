// app/static/js/test-progress.js - on the pages where a test is solved (test.html, simulator.html), not in the demo.
// Every answer is remembered at once, so a test that was closed (by the user, a crash, a power cut) goes on from the same question.
// /test-progress: on the website the server keeps it in the account (routes/test_progress.py); in the Windows program it is kept on the
// computer too (desktop/src/main/gateway.js), so it works without internet.
(function () {
    const EVERY_MS = window.IN_PROGRAM ? 10000 : 30000;          // the time that passed is also kept between two answers
    const AFTER_ANSWER_MS = window.IN_PROGRAM ? 0 : 400;          // quick answers one after another are sent together
    const sim = !!window.SIMULATOR_DATA;
    const list = sim ? questions : allQuestions;
    const type = sim ? 'simulator' : window.TEST_DATA.testType;
    const address = `/test-progress?test=${testId}&type=${type}`;
    let lastId = null, saved = '', earlier = 0, sending = null, waiting = true;          // waiting: nothing is saved before the user chose "Continue" or "Start again"

    const finished = () => (sim ? examFinished : testSubmitted);
    const seconds = () => (sim ? secondsLeft : Math.round((Date.now() - startTime) / 1000) + earlier);

    function save(force, leaving) {
        const given = JSON.stringify(answers);
        if (waiting || finished() || given === '{}' || (!force && given === saved)) return;
        if (given !== saved) {          // the question that was just answered
            const before = JSON.parse(saved || '{}');
            const changed = list.findIndex(q => answers[q.id] !== undefined && answers[q.id] !== before[q.id]);
            if (changed !== -1) lastId = list[changed].id;
        }
        saved = given;
        const asked = sim ? list : askedQuestions();
        const at = Math.max(0, asked.findIndex(q => q.id === lastId));
        sending = fetch(address, {
            method: 'POST', keepalive: !!leaving, headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question_ids: asked.map(q => q.id), answers, at, seconds: seconds(), shuffled: sim || window.TEST_DATA.isShuffleJs, revealed: !sim && answersSeen }),
        }).catch(() => {}).then(() => { sending = null; });
    }

    // where to go on: the first question without an answer after the last answered one
    function nextIdx(from) {
        const free = i => answers[list[i].id] === undefined;
        for (let i = from; i < list.length; i++) if (free(i)) return i;
        for (let i = 0; i < from; i++) if (free(i)) return i;
        return from;
    }

    function restore(p) {
        const known = new Set(list.map(q => String(q.id)));
        Object.keys(p.answers).forEach(id => { if (known.has(id)) answers[id] = p.answers[id]; });
        saved = JSON.stringify(answers);
        lastId = p.question_ids[p.at];          // not its place: the order may have been changed meanwhile
        const go = nextIdx(Math.max(0, list.findIndex(q => q.id === lastId)));
        if (sim) {
            secondsLeft = p.seconds;
            updateTimerDisplay();
            renderQuestion(go);
            if (everyQuestionAnswered()) onAllAnswered();
            return;
        }
        earlier = window.EARLIER_SECONDS = p.seconds;
        answersSeen = answersSeen || !!p.revealed;
        paintAnswers(0, nextRenderIdx);
        renderUpTo(go + 5);          // with something under it, so the question can stand in the middle of the screen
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

    /** Keeps what is asked now (js/choose-questions.js). */
    window.keepProgress = () => save(true);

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
    let soon = null;
    const saveSoon = () => { clearTimeout(soon); soon = setTimeout(save, AFTER_ANSWER_MS); };
    ['change', 'click', 'keyup'].forEach(e => document.addEventListener(e, saveSoon));
    if (!window.IN_PROGRAM) window.addEventListener('pagehide', () => save(true, true));          // the page is left right after an answer
    // the way out: the last answer is written first, so the page after this one already has it on its button
    const LEAVE_WAIT_MS = 1500;
    document.addEventListener('click', function (e) {
        const link = e.target.closest('a[data-back]');
        if (!link || e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey) return;
        clearTimeout(soon);
        save();
        if (!sending) return;
        e.preventDefault();
        Promise.race([sending, new Promise(done => setTimeout(done, LEAVE_WAIT_MS))]).then(() => { window.location.href = link.href; });
    });
    const timer = setInterval(function () {
        if (!finished()) { save(true); return; }
        clearInterval(timer);
        fetch(address, { method: 'DELETE' }).catch(() => {});
    }, EVERY_MS);
}());
