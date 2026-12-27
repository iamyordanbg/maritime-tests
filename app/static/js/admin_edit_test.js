// app/static/js/admin_edit_test.js
// Admin Edit Test — извлечена от app/templates/admin/edit_test.html (Правило 1+2).
// Очаква window.TEST_DATA = {id, isDemo} - сетнат от малка data-инжекция
// в темплейта, преди този файл.

const testId = window.TEST_DATA.id;

document.getElementById('et-demo-btn').addEventListener('click', confirmDemo);
document.getElementById('et-delete-btn').addEventListener('click', confirmDeleteTest);
document.getElementById('et-save-btn').addEventListener('click', saveAll);
document.getElementById('questionsContainer').addEventListener('change', function(e) {
    if (e.target.classList.contains('q-correct-radio')) markCorrect(e.target);
});
document.getElementById('questionsContainer').addEventListener('click', function(e) {
    if (e.target.classList.contains('q-correct-radio')) markCorrect(e.target);     // и върху вече избрания: така админът потвърждава отговора при разминаване
});

// Бутон „Correction“: бледен, когато всички въпроси имат верен отговор и няма разминаване с колоната на файла; жълт, докато има въпроси без верен отговор или с разминаване;
// всяко натискане скролва до следващия такъв въпрос (кръгово). Източник на истина е жълтото съобщение във всеки такъв въпрос.
let lastCorrectionBox = null;
function unansweredBoxes() {
    return [...document.querySelectorAll('[data-qidx]')].filter(b => b.querySelector('.et-nocorrect'));
}
function refreshCorrection() {
    const btn = document.getElementById('et-correction-btn');
    const todo = unansweredBoxes().length > 0;
    btn.disabled = !todo;
    btn.classList.toggle('is-active', todo);
    btn.title = todo ? btn.dataset.titleTodo : btn.dataset.titleOk;
}
function goToCorrection() {
    const boxes = unansweredBoxes();
    if (!boxes.length) return;
    const after = lastCorrectionBox ? boxes.findIndex(b => b.compareDocumentPosition(lastCorrectionBox) & Node.DOCUMENT_POSITION_PRECEDING) : -1;
    const box = boxes[after >= 0 ? after : 0];
    lastCorrectionBox = box;
    box.scrollIntoView({ behavior: 'smooth', block: 'center' });
    box.classList.add('et-flash');
    setTimeout(() => box.classList.remove('et-flash'), 1500);
}
document.getElementById('et-correction-btn').addEventListener('click', goToCorrection);
refreshCorrection();

function markCorrect(radio) {
    const box = radio.closest('[data-qidx]');
    const warn = box.querySelector('.et-nocorrect');
    if (warn) warn.remove();                    // верният е избран — предупреждението пада
    refreshCorrection();
    box.querySelectorAll('.opt-wrap').forEach(wrap => {
        const r = wrap.querySelector('input[type="radio"]');
        const t = wrap.querySelector('.opt-text');
        const ok = r && r.checked;
        wrap.className = `opt-wrap flex items-center gap-2 p-1.5 rounded border ${ok ? 'border-emerald-500/50 bg-emerald-500/5' : 'border-slate-700/40 bg-[#1C2541]/40'}`;
        if (t) t.className = `opt-text flex-1 bg-transparent text-[14px] border-none focus:outline-none ${ok ? 'text-emerald-400 font-bold' : 'text-slate-300'}`;
    });
}

async function saveAll() {
    const boxes = document.querySelectorAll('[data-qidx]');
    const updated = [];
    const letters = ['a','b','c','d','e','f','g','h'];
    boxes.forEach(box => {
        const qId = parseInt(box.dataset.qid);
        const qText = box.querySelector('.q-text').value;
        const options = [];
        box.querySelectorAll('.opt-wrap').forEach((wrap, oIdx) => {
            const radio = wrap.querySelector('input[type="radio"]');
            const textInput = wrap.querySelector('.opt-text');
            options.push({ letter: letters[oIdx] || 'x', text: textInput ? textInput.value : '', isCorrect: radio ? radio.checked : false });
        });
        updated.push({ id: qId, question: qText, options, conflict: !!box.querySelector('.et-conflict') });     // непотвърденото разминаване остава за проверка
    });
    try {
        const res = await fetch(`/admin/tests/${testId}/questions`, {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ questions: updated })
        });
        const data = await res.json();
        // Заглавие/ниво след въпросите: при комбинирано ниво копието се прави от вече запазените въпроси
        const infoRes = await fetch(`/admin/tests/${testId}/update-info`, {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(Object.assign({ title: document.getElementById('testTitle').value, level: document.getElementById('testLevel').value, tonnage: (document.getElementById('testTonnage') || {}).value },
                examsToSave()))
        });
        const info = await infoRes.json();
        if (info.level) document.getElementById('testLevel').value = info.level;
        if (info.error) { alert(info.error); return; }
        if (data.success && info.success) {
            const t = document.createElement('div');
            t.className = 'fixed bottom-6 right-6 z-[100] px-4 py-3 rounded-xl text-[14px] font-bold shadow-2xl border bg-emerald-500/20 border-emerald-500/40 text-emerald-300';
            t.textContent = '✓ Changes saved!' + (info.created_levels && info.created_levels.length ? ' Copy created for: ' + info.created_levels.join(', ') : '');
            document.body.appendChild(t);
            setTimeout(() => t.remove(), 3000);
        }
    } catch(e) { alert('Error saving!'); }
}

// The exams ticked in the picker of a US Deck test. A test not placed yet keeps saving its title / questions without them; once it is placed,
// unticking every exam is refused by the server (it must appear somewhere).
function examsToSave() {
    if (!document.getElementById('testExams')) return {};
    const codes = examCodesChecked('testExams');
    return codes.length || window.TEST_DATA.hasExams ? { exam_codes: codes } : {};
}

async function confirmDeleteTest() {
    if (!confirm('Are you sure? This action is irreversible!')) return;
    try {
        const res = await fetch(`/admin/tests/${testId}/delete`, { method: 'POST' });
        const data = await res.json();
        if (data.success) window.location.href = '/admin/tests';
        else alert(data.error || 'The test could not be deleted.');
    } catch (e) { alert('The test could not be deleted.'); }
}

function confirmDemo() {
    const isDemo = window.TEST_DATA.isDemo;
    const msg = isDemo ? 'Deactivate demo for this test?' : 'Activate this test as demo?';
    if (!confirm(msg)) return;
    fetch(`/admin/demo/toggle/${testId}`, {
        method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'}
    })
    .then(r => r.json())
    .then(data => { if (data.success) location.reload(); })
    .catch(err => alert('Error: ' + err));
}
