// app/static/js/question-order.js - Test, a part of a test, All Mistakes -> Load: the setting "Order of the questions" (by number / shuffled) of the reading settings.
// It works at once, also in the middle of the test: the answers stay and so does the question on the screen, only the ones around it change.
// When the page opens it starts from the first question without an answer.
(function () {
    const { pref, ids, numbers } = window.QUESTION_ORDER;          // numbers: [id, number in the whole test]; All Mistakes: only the ids in their order
    const place = new Map(numbers || ids.map((id, i) => [id, i]));
    if (numbers) window.questionNumber = id => place.get(id);          // test.js: the number on the question
    const byNumber = (a, b) => place.get(a.id) - place.get(b.id);
    const inOrder = list => list.every((q, i) => !i || byNumber(list[i - 1], q) < 0);

    function shuffled(list) {
        const out = list.slice();
        do {
            for (let i = out.length - 1; i > 0; i--) {
                const j = Math.floor(Math.random() * (i + 1));
                [out[i], out[j]] = [out[j], out[i]];
            }
        } while (out.length > 1 && inOrder(out));
        return out;
    }

    let opened = false;
    // a test that goes on comes in the order it was left
    window.TEST_DATA.isShuffleJs = !inOrder(allQuestions);

    /** Called with the settings every time they are applied (test.js onPrefsApplied). */
    window.applyQuestionOrder = function (prefs) {
        const mix = prefs[pref] === 'mix';
        const opening = !opened;
        opened = true;
        if (testSubmitted || mix === window.TEST_DATA.isShuffleJs) return;
        window.TEST_DATA.isShuffleJs = mix;
        const list = mix ? shuffled(allQuestions) : allQuestions.slice().sort(byNumber);
        if (opening) replaceQuestions(list, Math.max(0, list.findIndex(q => answers[q.id] === undefined && !leftOut.has(q.id))));
        else {
            const at = isSingle() ? singleIdx : getCurrentTopQuestionIndex(), shown = allQuestions[at];
            if (mix) { list[list.indexOf(shown)] = list[at]; list[at] = shown; }          // shuffled around it
            replaceQuestions(list, list.indexOf(shown), true);
        }
        if (window.keepProgress) window.keepProgress();
    };
    if (window._testPrefs) window.applyQuestionOrder(window._testPrefs);          // the settings came before this file
}());
