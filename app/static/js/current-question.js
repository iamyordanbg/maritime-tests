// app/static/js/current-question.js - All Mistakes on a phone: the number of the shown question, first in the header (css/test-page.css shows it there).
// One question at a time: that question. In the list: the one at a line that goes from under the header (top of the page) to the bottom of the
// screen (end of the page), so the last questions get their turn too.
(function () {
    const HEADER = 90;
    const el = document.getElementById('qNow');

    function shown() {
        if (isSingle()) return singleIdx;
        const page = document.documentElement, way = page.scrollHeight - window.innerHeight;
        const line = HEADER + (way > 0 ? Math.min(1, Math.max(0, window.scrollY / way)) : 0) * (window.innerHeight - HEADER);
        let at = 0;
        for (let i = 1; i < nextRenderIdx; i++) {
            if (document.getElementById('qbox_' + i).getBoundingClientRect().top > line) break;
            at = i;
        }
        return at;
    }

    /** Called by test.js when other questions or another layout come into the page. */
    window.showQuestionNumber = function () {
        const q = allQuestions[shown()];
        el.textContent = q ? '#' + q.id : '';
    };

    let waiting = false;
    window.addEventListener('scroll', function () {
        if (waiting) return;
        waiting = true;
        requestAnimationFrame(() => { waiting = false; window.showQuestionNumber(); });
    }, { passive: true });
    document.addEventListener('DOMContentLoaded', window.showQuestionNumber);
}());
