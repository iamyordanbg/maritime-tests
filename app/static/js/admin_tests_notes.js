// app/static/js/admin_tests_notes.js
// Admin Tests: известията от прегледа на файла преди качване (слети снимки, въпроси без верен отговор, по-малко отговори...).
// sheetNotes(sheets) -> [{ text, error }] САМО за подадените листове. При файл с няколко листа се вика поотделно за всеки лист
// и известието се показва под самия лист (в него няма имена на листове — то е само за него); при един лист — общо под броячите.
// Ползва fewAnswersItem() от admin_tests.js (вика се чак при показване).
// Ред от списъка „несъответствия“: въпрос в приложението, ред във файла, какво е отбелязано в текста и какво казва колоната
function conflictItem(n) {
    return 'Question ' + n.id + ' (file row ' + n.row + '): marked ' + n.marked.join(' + ') + ', column says ' + n.column;
}

const FEW_ANSWERS_SHOWN = 60;      // най-много толкова реда в известието (останалите се броят)

function sheetNotes(sheets) {
    const sum = (k) => sheets.reduce((n, sh) => n + (sh[k] || 0), 0);
    const notes = [];
    const add = (text, error) => notes.push({ text: text, error: !!error });
    const items = (key, fmt) => sheets.flatMap(sh => (sh[key] || []).map(fmt));
    const listed = (arr) => arr.slice(0, 30).join(', ') + (arr.length > 30 ? ' …' : '');

    if (sum('pictures_merged') > 0) {
        const where = items('merged_places', n => 'Question ' + n.id + ' (file row ' + n.row + '): ' + (n.where === 'question' ? 'the question' : 'answer ' + n.where + ')') + ', ' + n.count + ' pictures');
        add(sum('pictures_merged') + ' pictures sit together with another picture in the same place: ' + listed(where) + '. The number is the question number in the app (Edit shows the same number); the file row is in brackets. The pictures of one place are combined into one image, so ' + sum('images_stored') + ' images will be stored (nothing is lost).');
    }
    if (sum('text_boxes_in_file') > 0) {      // плаващи текстови кутийки (формули) над клетките: не са снимки и не са клетки
        add(sum('text_boxes_in_file') + ' text boxes (formulas) are read from the file: ' + sum('text_boxes_in_answers') + ' added to answers, ' + sum('text_boxes_in_questions') + ' to questions. They are not counted as pictures.');
    }
    if (sum('text_boxes_unread') > 0) {
        add(sum('text_boxes_unread') + ' text boxes cannot be placed (no question above them, or the question has no marked correct answer).', true);
    }
    if (sum('questions_no_correct') > 0) {      // качват се; админът отбелязва верния отговор ръчно в редактора
        add(sum('questions_no_correct') + ' questions have no marked correct answer: ' + listed(items('no_correct', n => 'Question ' + n.id + ' (file row ' + n.row + ')')) + '. The number is the question number in the app (Edit shows the same number); the file row is in brackets. They are imported; open the test in Edit and choose the correct answer. Until then they are not shown to users.', true);
    }
    if (sum('questions_few_answers') > 0) {        // по-малко отговори от обичайното за файла (или никакви): проверка във файла/в Edit
        // Заглавие + по един ред за въпрос: „Question 5 (7): 2 of 4 answers“ = въпрос 5 в приложението (ред 7 във файла), намерени 2 отговора от обичайните 4
        const rows = items('few_answers', fewAnswersItem);
        add(sum('questions_few_answers') + ' questions have fewer answers than usual for this file. Each line: question number in the app (row in the file): answers found of the usual number. Check them in the file (a missing answer, or a question split over two rows) or add the answer in Edit after the upload.', true);
        notes[notes.length - 1].lines = rows.slice(0, FEW_ANSWERS_SHOWN).concat(rows.length > FEW_ANSWERS_SHOWN ? ['… and ' + (rows.length - FEW_ANSWERS_SHOWN) + ' more'] : []);
    }
    if (sum('questions_conflicts') > 0) {      // PDF: удебеленият/оцветеният отговор не е този от колоната „Correct answer“
        add(sum('questions_conflicts') + ' questions: the answer marked in the text (bold or colour) is not the one in the "Correct answer" column: ' + listed(items('conflicts', conflictItem)) + '. The marked answer is imported. Check them in the file, or in Edit after the upload.', true);
    }
    if (sum('questions_joined') > 0) {      // двуредови въпроси (слети клетки / рамка), залепени в един
        add(sum('questions_joined') + ' questions are written on two rows in the file (merged cells or one frame) and are imported as one question each.');
    }
    if (sum('questions_skipped') > 0) {
        add(sum('questions_skipped') + ' rows are not imported (a row number but no question) — nothing is guessed.', true);
    }
    if (sum('pictures_unreadable') > 0) {
        add(sum('pictures_unreadable') + ' of ' + sum('pictures_in_file') + ' pictures in the file cannot be imported (unsupported format, a vector drawing, or a question without a marked correct answer).', true);
    }
    return notes;
}

// Слага известията в елемент: един абзац на известие; червеникавият цвят е за предупрежденията
function paintNotes(el, notes) {
    el.textContent = '';
    notes.forEach((n) => {
        const p = document.createElement('p');
        p.className = 'tt-note-line';
        p.textContent = n.text;
        el.appendChild(p);
        (n.lines || []).forEach((line) => {        // списък: по един ред на въпрос, един под друг
            const item = document.createElement('p');
            item.className = 'tt-note-line tt-note-item';
            item.textContent = line;
            el.appendChild(item);
        });
    });
    el.classList.toggle('hidden', !notes.length);
}
