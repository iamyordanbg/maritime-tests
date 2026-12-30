// app/static/js/mistakes-order.js - All Mistakes -> Load: the setting "Order of the questions" (by number / shuffled) of the reading settings.
// It works at once, also in the middle of the test: the answers stay, the test goes on from the first question without an answer.
(function () {
    const place = new Map(window.MISTAKES_CHOICE.order.map((id, i) => [id, i]));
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

    // a test that goes on comes in the order it was left
    window.TEST_DATA.isShuffleJs = !inOrder(allQuestions);

    /** Called with the settings every time they are applied (test.js onPrefsApplied). */
    window.applyMistakesOrder = function (order) {
        const mix = order === 'mix';
        if (testSubmitted || mix === window.TEST_DATA.isShuffleJs) return;
        window.TEST_DATA.isShuffleJs = mix;
        const list = mix ? shuffled(allQuestions) : allQuestions.slice().sort(byNumber);
        replaceQuestions(list, Math.max(0, list.findIndex(q => answers[q.id] === undefined && !leftOut.has(q.id))));
        if (window.keepProgress) window.keepProgress();
    };
    if (window._testPrefs) window.applyMistakesOrder(window._testPrefs.mistakes_order);          // the settings came before this file
}());
