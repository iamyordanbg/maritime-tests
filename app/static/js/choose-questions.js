// app/static/js/choose-questions.js - only in the Windows program, All Mistakes: the popup "Choose questions" (user/_choose_questions.html).
// Save keeps the choice for all runs of All Mistakes and the test goes on at once: with the given answers, without the questions switched off.
(function () {
    const modal = document.getElementById('choiceModal');
    const all = document.getElementById('choiceAll');
    const save = document.getElementById('choiceSave');
    const note = document.getElementById('choiceNone'), leaveOne = note.textContent;
    const boxes = [...modal.querySelectorAll('.js-choice')];
    const start = boxes.map(b => b.checked);

    function show() {
        const on = boxes.filter(b => b.checked).length;
        document.getElementById('choiceCount').textContent = `${on} / ${boxes.length}`;
        note.textContent = leaveOne;
        note.style.display = on ? 'none' : 'block';
        all.checked = on === boxes.length;
        save.disabled = !on;
    }

    window.openChoice = function () {
        closeSimMenu();
        boxes.forEach((b, i) => { b.checked = start[i]; });
        show();
        modal.style.display = 'block';
    };
    window.closeChoice = function () { modal.style.display = 'none'; };

    window.saveChoice = async function () {
        const changes = boxes.filter((b, i) => b.checked !== start[i]).map(b => ({ question_id: Number(b.value), excluded: !b.checked }));
        if (!changes.length) { closeChoice(); return; }
        save.disabled = true;
        try {
            const res = await fetch(`/all-mistakes/${modal.dataset.testId}/exclude`, {
                method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' }, body: JSON.stringify({ changes }),
            });
            if (res.ok) { await goOnWith(boxes.filter(b => b.checked).map(b => Number(b.value))); return; }
        } catch (err) { /* said below */ }
        save.disabled = false;
        note.textContent = t('Could not save. Try again.');
        note.style.display = 'block';
    };

    all.addEventListener('change', () => { boxes.forEach(b => { b.checked = all.checked; }); show(); });
    modal.querySelector('.choice-list').addEventListener('change', show);
    modal.addEventListener('keydown', e => { if (e.key !== 'Escape') e.stopPropagation(); });          // Space switches a question here, it does not turn the page of the test
    document.addEventListener('keydown', e => { if (e.key === 'Escape') closeChoice(); });
    if (!start.includes(true)) openChoice();          // everything was switched off: nothing to solve before some are on again
}());
