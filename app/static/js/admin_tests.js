// app/static/js/admin_tests.js
// Admin Tests управление — извлечена от app/templates/admin/tests.html (Правило 1+2).
// Очаква window.ALL_TESTS (data-инжекция от Jinja) за търсенето.

let selectedFile = null;
let uploadCategory = 'deck';

// ---------- Event wiring (заменя премахнатите onclick/oninput/onchange) ----------
document.querySelectorAll('.tt-upload-btn').forEach(btn => {
    btn.addEventListener('click', () => openUploadModal(btn.dataset.cat));
});
document.getElementById('tt-upload-close-x').addEventListener('click', closeUploadModal);
document.getElementById('tt-upload-cancel-btn').addEventListener('click', closeUploadModal);
document.getElementById('submitBtn').addEventListener('click', () => submitUpload());
document.getElementById('uploadTitle').addEventListener('input', function() { checkTitleDuplicate(this.value); });
document.getElementById('dropZone').addEventListener('click', () => document.getElementById('fileInput').click());
document.getElementById('tt-search-btn').addEventListener('click', performSearchInline);
document.getElementById('tt-search-modal-close-btn').addEventListener('click', closeSearchModal);
document.getElementById('searchModalInput').addEventListener('input', function() { runSearch(this.value); });
document.getElementById('searchModal').addEventListener('click', function(e) {
    if (e.target === this) closeSearchModal();
});
document.addEventListener('click', function(e) {
    const editBtn = e.target.closest('.tt-edit-btn');
    if (editBtn) openEditModal(editBtn.dataset.testid, editBtn.dataset.title);
});

function openUploadModal(cat) {
    uploadCategory = cat;
    const etoOpt = document.getElementById('etoOption');
    const levelSelect = document.getElementById('uploadLevel');
    if (cat === 'engine') {
        etoOpt.classList.remove('hidden');
    } else {
        etoOpt.classList.add('hidden');
        if (levelSelect.value === 'ETO') levelSelect.value = 'Operational Level';
    }
    document.getElementById('uploadModal').classList.add('tt-modal-open');
}
function closeUploadModal() {
    document.getElementById('uploadModal').classList.remove('tt-modal-open');
    document.getElementById('fileInfo').classList.add('hidden');
    resetFileCount();
    document.getElementById('uploadProgress').classList.add('hidden');
    document.getElementById('fileInput').value = '';
    document.getElementById('uploadTitle').value = '';
    selectedFile = null;
    sheetData = [];
    resetSubmitBtn();
}

// Брояч в картата за импорт: колко въпроса и колко снимки (във въпросите и отговорите) има избраният файл
let countRequestId = 0;
let sheetData = [];
function resetFileCount() {
    countRequestId++;
    document.getElementById('fileCount').classList.add('hidden');
    sheetData = [];
}
async function countFilePictures(file) {
    const myId = ++countRequestId;
    const box = document.getElementById('fileCount');
    const loading = document.getElementById('fileCountLoading');
    const result = document.getElementById('fileCountResult');
    const note = document.getElementById('fileCountNote');
    sheetData = [];
    document.getElementById('fileSheets').classList.add('hidden');
    box.classList.remove('hidden'); loading.classList.remove('hidden');
    result.classList.add('hidden'); note.classList.add('hidden');
    note.classList.remove('is-error');
    const fd = new FormData();
    fd.append('file', file);
    let data = null;
    try {
        data = await (await fetch('/admin/tests/preview', { method: 'POST', body: fd })).json();
    } catch (e) {
        data = { error: 'Could not count the file' };
    }
    if (myId !== countRequestId) return;      // междувременно е избран друг файл или картата е затворена
    loading.classList.add('hidden');
    if (!data.success) {
        note.textContent = 'Could not count: ' + (data.error || 'unknown error');
        note.classList.add('is-error'); note.classList.remove('hidden');
        return;
    }
    sheetData = data.sheets || [];
    renderSheets();
    renderCounts();
}

// Листове във файла: ред за всеки лист (име, въпроси, снимки) с бутон само за него; най-долу — бутон за всички листове
function sheetsWithQuestions() { return sheetData.filter(sh => sh.questions); }
function resetSubmitBtn() {
    const btn = document.getElementById('submitBtn');
    btn.disabled = false;
    const all = sheetData.length > 1 ? sheetsWithQuestions().length : 0;
    btn.innerHTML = '<i class="fa-solid fa-upload mr-1"></i> ' + (all > 1 ? 'Import all sheets (' + all + ')' : 'Import');
    document.querySelectorAll('.tt-sheet-btn').forEach(b => { b.disabled = b.dataset.empty === '1'; });
}
function renderSheets() {
    const wrap = document.getElementById('fileSheets');
    const list = document.getElementById('fileSheetList');
    list.textContent = '';
    wrap.classList.toggle('hidden', sheetData.length < 2);
    sheetData.forEach((sh) => {
        const row = document.createElement('div');
        row.className = 'tt-sheet' + (sh.questions ? '' : ' is-empty');
        const name = document.createElement('span');
        name.className = 'tt-sheet-name'; name.textContent = sh.name;
        const nums = document.createElement('span');
        nums.className = 'tt-sheet-nums';
        if (sh.error) { nums.textContent = 'cannot be read: ' + sh.error; nums.classList.add('is-error'); }
        else if (!sh.questions) nums.textContent = 'no questions';
        else nums.textContent = sh.questions + ' questions · ' + sh.pictures_total + ' pictures · ' + sh.answer_pictures + ' in answers';
        const btn = document.createElement('button');
        btn.type = 'button'; btn.className = 'tt-sheet-btn';
        btn.dataset.empty = sh.questions ? '0' : '1'; btn.disabled = !sh.questions;
        btn.innerHTML = '<i class="fa-solid fa-upload mr-1"></i> Import this sheet';
        btn.addEventListener('click', () => submitUpload([sh.index]));
        row.append(name, nums, btn);
        list.appendChild(row);
    });
    resetSubmitBtn();
}
function renderCounts() {
    const pick = sheetsWithQuestions();
    const sum = (k) => pick.reduce((n, sh) => n + (sh[k] || 0), 0);
    document.getElementById('fcQuestions').textContent = sum('questions');
    document.getElementById('fcPictures').textContent = sum('pictures_total');
    document.getElementById('fcQPictures').textContent = sum('question_pictures');
    document.getElementById('fcAPictures').textContent = sum('answer_pictures');
    document.getElementById('fileCountResult').classList.remove('hidden');
    const note = document.getElementById('fileCountNote');
    note.classList.add('hidden'); note.classList.remove('is-error'); note.textContent = '';
    const merged = sum('pictures_merged'), unreadable = sum('pictures_unreadable');
    if (merged > 0) {
        note.textContent = merged + ' pictures sit together with another picture on the same question or answer. They are combined into one image, so ' + sum('images_stored') + ' images will be stored (nothing is lost).';
        note.classList.remove('hidden');
    }
    const boxes = sum('text_boxes_in_file');
    if (boxes > 0) {      // плаващи текстови кутийки (формули) над клетките: не са снимки и не са клетки
        const txt = boxes + ' text boxes (formulas) are read from the file: ' + sum('text_boxes_in_answers') + ' added to answers, ' + sum('text_boxes_in_questions') + ' to questions. They are not counted as pictures.';
        note.textContent = note.textContent ? note.textContent + ' ' + txt : txt;
        note.classList.remove('hidden');
    }
    if (sum('text_boxes_unread') > 0) {
        const lost = sum('text_boxes_unread') + ' text boxes cannot be placed (no question above them, or the question has no marked correct answer).';
        note.textContent = note.textContent ? note.textContent + ' ' + lost : lost;
        note.classList.add('is-error'); note.classList.remove('hidden');
    }
    const noCorrect = sum('questions_no_correct');
    if (noCorrect > 0) {      // качват се; админът отбелязва верния отговор ръчно в редактора
        const items = pick.flatMap(sh => (sh.no_correct || []).map(n => (pick.length > 1 ? sh.name + ': ' : '') + 'Question ' + n.id + ' (file row ' + n.row + ')'));
        const nc = noCorrect + ' questions have no marked correct answer: ' + items.slice(0, 30).join(', ') + (items.length > 30 ? ' …' : '') + '. The number is the question number in the app (Edit shows the same number); the file row is in brackets. They are imported; open the test in Edit and choose the correct answer. Until then they are not shown to users.';
        note.textContent = note.textContent ? note.textContent + ' ' + nc : nc;
        note.classList.add('is-error'); note.classList.remove('hidden');
    }
    const few = sum('questions_few_answers');
    if (few > 0) {        // по-малко отговори от обичайното за файла (или никакви): проверка във файла/в Edit
        const items = pick.flatMap(sh => (sh.few_answers || []).map(n => (pick.length > 1 ? sh.name + ': ' : '') + fewAnswersItem(n)));
        const fw = few + ' questions have fewer answers than usual for this file: ' + items.slice(0, 30).join(', ') + (items.length > 30 ? ' …' : '') + '. Check them in the file (a missing answer, or a question split over two rows) or add the answer in Edit after the upload.';
        note.textContent = note.textContent ? note.textContent + ' ' + fw : fw;
        note.classList.add('is-error'); note.classList.remove('hidden');
    }
    if (sum('questions_joined') > 0) {      // двуредови въпроси (слети клетки / рамка), залепени в един
        const jn = sum('questions_joined') + ' questions are written on two rows in the file (merged cells or one frame) and are imported as one question each.';
        note.textContent = note.textContent ? note.textContent + ' ' + jn : jn;
        note.classList.remove('hidden');
    }
    if (sum('questions_skipped') > 0) {
        const sk = sum('questions_skipped') + ' rows are not imported (a row number but no question) — nothing is guessed.';
        note.textContent = note.textContent ? note.textContent + ' ' + sk : sk;
        note.classList.add('is-error'); note.classList.remove('hidden');
    }
    if (unreadable > 0) {
        const warn = unreadable + ' of ' + sum('pictures_in_file') + ' pictures in the file cannot be imported (unsupported format, a vector drawing, or a question without a marked correct answer).';
        note.textContent = note.textContent ? note.textContent + ' ' + warn : warn;
        note.classList.add('is-error'); note.classList.remove('hidden');
    }
}

function fileChosen(file) {
    selectedFile = file;
    document.getElementById('fileName').textContent = file.name;
    document.getElementById('fileInfo').classList.remove('hidden');
    countFilePictures(file);
}

document.getElementById('fileInput').addEventListener('change', (e) => {
    if (e.target.files[0]) fileChosen(e.target.files[0]);
});

const dz = document.getElementById('dropZone');
dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('border-[#34d399]/60'); });
dz.addEventListener('dragleave', () => dz.classList.remove('border-[#34d399]/60'));
dz.addEventListener('drop', e => {
    e.preventDefault(); dz.classList.remove('border-[#34d399]/60');
    if (e.dataTransfer.files[0]) fileChosen(e.dataTransfer.files[0]);
});

// Делегиран listener за динамично инжектираните "duplicate note" бутони
// (Save as.../Cancel) - заменя предишните onclick="..." в generated HTML.
document.addEventListener('click', function(e) {
    const saveBtn = e.target.closest('.tt-dupnote-save');
    if (saveBtn) {
        if (saveBtn.dataset.mode === 'force') uploadWithForce(saveBtn.dataset.title);
        else continueUpload(saveBtn.dataset.title);
        return;
    }
    if (e.target.closest('.tt-dupnote-cancel')) {
        document.getElementById('duplicateNote')?.remove();
    }
});

async function submitUpload(onlySheets) {
    if (!selectedFile) { alert('Select file!'); return; }
    if (!document.getElementById('uploadTonnage').value) { alert('Choose the vessel tonnage first.'); return; }

    const titleVal = document.getElementById('uploadTitle').value;
    const filename = selectedFile.name.replace(/\.(xlsx|xls|pdf)$/i, '');
    const checkTitle = titleVal || filename;
    if (sheetData.length > 1) { await continueUpload(checkTitle, onlySheets); return; }   // листовете получават свои заглавия

    const checkRes = await fetch(`/admin/tests/next-title?title=${encodeURIComponent(checkTitle)}`);
    const checkData = await checkRes.json();

    if (checkData.duplicate) {
        const existing = document.getElementById('duplicateNote');
        if (existing) existing.remove();
        const note = document.createElement('div');
        note.id = 'duplicateNote';
        note.className = 'mt-2 bg-amber-500/10 border border-amber-500/30 rounded-lg p-2 text-[11px] text-amber-300';
        note.innerHTML = `⚠️ Test with name <b>"${checkTitle}"</b> already exists.<br>
            <div class="tt-dupnote-actions">
                <button class="tt-dupnote-save" data-mode="continue" data-title="${checkData.title}">Save as "${checkData.title}"</button>
                <button class="tt-dupnote-cancel">Cancel</button>
            </div>`;
        document.getElementById('uploadProgress').after(note);
        return;
    }

    await continueUpload(checkTitle, onlySheets);
}

async function continueUpload(finalTitle, onlySheets) {
    const existing = document.getElementById('duplicateNote');
    if (existing) existing.remove();

    document.getElementById('uploadProgress').classList.remove('hidden');
    document.querySelectorAll('.tt-sheet-btn').forEach(b => { b.disabled = true; });
    document.getElementById('submitBtn').disabled = true;
    document.getElementById('submitBtn').innerHTML = '<i class="fa-solid fa-spinner fa-spin mr-1"></i> Processing...';

    const fd = new FormData();
    fd.append('file', selectedFile);
    fd.append('title', finalTitle);
    fd.append('category', uploadCategory);
    fd.append('level', document.getElementById('uploadLevel').value);
    fd.append('tonnage', document.getElementById('uploadTonnage').value);
    if (sheetData.length) {
        fd.append('sheets', JSON.stringify(onlySheets || sheetsWithQuestions().map(sh => sh.index)));
    }

    try {
        const res = await fetch('/admin/tests/upload', { method: 'POST', body: fd });
        const data = await res.json();

        if (data.duplicate) {
            const titleRes = await fetch(`/admin/tests/next-title?title=${encodeURIComponent(data.title)}`);
            const titleData = await titleRes.json();
            const nextTitle = titleData.title;

            const existing = document.getElementById('duplicateNote');
            if (existing) existing.remove();

            const note = document.createElement('div');
            note.id = 'duplicateNote';
            note.className = 'mt-2 bg-amber-500/10 border border-amber-500/30 rounded-lg p-2 text-[11px] text-amber-300';
            note.innerHTML = `⚠️ Test with name <b>"${data.title}"</b> already exists.<br>
                <div class="tt-dupnote-actions">
                    <button class="tt-dupnote-save" data-mode="force" data-title="${nextTitle}">Save as "${nextTitle}"</button>
                    <button class="tt-dupnote-cancel">Cancel</button>
                </div>`;
            document.getElementById('uploadProgress').after(note);
            resetSubmitBtn();
            return;
        }

        if (data.success) {
            warnImageResult(data);
            closeUploadModal();
            location.reload();
        } else {
            alert('Error: ' + data.error);
            closeUploadModal();
        }
    } catch(e) {
        alert('Error uploading file');
        closeUploadModal();
    }
}

// Резултат от качването на снимките: колко са записани от очакваните и кои въпроси са останали без снимка
function warnImageResult(data) {
    if (data.tests) { data.tests.forEach(t => warnImageResult(Object.assign({ prefix: t.title + ': ' }, t))); return; }
    if (data.images_expected > data.images_saved) {
        const q = (data.images_failed || []);
        const list = q.length ? ' Questions without picture: ' + q.slice(0, 30).join(', ') + (q.length > 30 ? ' … (' + q.length + ' total)' : '') + '.' : '';
        alert((data.prefix || '') + 'Test saved, but only ' + data.images_saved + ' of ' + data.images_expected + ' images were stored.' + list + ' Delete the test and upload it again.');
    }
    warnUnreadablePictures(data.images_unreadable, data.prefix);
    warnNoCorrect(data.no_correct, data.prefix);
    warnFewAnswers(data.few_answers, data.prefix);
}

// Ред от списъка „по-малко отговори“: номер на въпроса в приложението (None = ред без отговори, който не се качва) и ред във файла
function fewAnswersItem(n) {
    if (n.id === null || n.id === undefined) return 'file row ' + n.row + ' (no answers, not imported)';
    return 'Question ' + n.id + ' (file row ' + n.row + '): ' + n.count + ' of ' + n.usual + ' answers';
}

// Въпроси с по-малко отговори от обичайното за файла — след качването
function warnFewAnswers(list, prefix) {
    if (list && list.length) {
        alert((prefix || '') + list.length + ' question(s) have fewer answers than usual for this file: ' + list.slice(0, 30).map(fewAnswersItem).join(', ') + (list.length > 30 ? ' …' : '') + '. The number is the question number in the app. Open the test in Edit to add the missing answer.');
    }
}

// Въпроси, качени без верен отговор: кои са (ред във файла) — админът ги отбелязва ръчно в редактора
function warnNoCorrect(list, prefix) {
    if (list && list.length) {
        alert((prefix || '') + list.length + ' question(s) were imported WITHOUT a correct answer: ' + list.slice(0, 30).map(n => 'Question ' + n.id + ' (file row ' + n.row + ')').join(', ') + (list.length > 30 ? ' …' : '') + '. The number is the question number in the app (Edit shows the same number). Open the test in Edit and choose the correct answer. Until then these questions are not shown to users.');
    }
}

// Снимки във файла, които не са импортирани (непознат формат, векторна схема или няколко снимки на един въпрос)
function warnUnreadablePictures(count, prefix) {
    if (count > 0) {
        alert((prefix || '') + 'Test saved, but ' + count + ' picture(s) in the file could not be imported (unsupported format, a vector drawing, or a question without a marked correct answer). Check the questions that should have a picture.');
    }
}

let titleCheckTimeout = null;
async function checkTitleDuplicate(title) {
    clearTimeout(titleCheckTimeout);
    const note = document.getElementById('titleDupNote');
    if (!title || title.length < 3) { note.classList.add('hidden'); return; }
    titleCheckTimeout = setTimeout(async () => {
        try {
            const res = await fetch(`/admin/tests/next-title?title=${encodeURIComponent(title)}`);
            const data = await res.json();
            if (data.duplicate) {
                document.getElementById('titleDupText').textContent = `Already exists — will be saved as "${data.title}"`;
                note.classList.remove('hidden');
            } else {
                note.classList.add('hidden');
            }
        } catch(e) {}
    }, 400);
}

async function uploadWithForce(newTitle) {
    try {
        const res = await fetch('/admin/tests/force-upload', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ title: newTitle })
        });
        const data = await res.json();
        if (data.success) { warnImageResult(data); closeUploadModal(); location.reload(); }
        else alert('Error: ' + (data.error || 'Unknown error'));
    } catch(e) { alert('Error uploading'); }
}

async function deleteTest(id) {
    if (!confirm('Delete this test?')) return;
    try {
        const res = await fetch(`/admin/tests/${id}/delete`, { method: 'POST' });
        const data = await res.json();
        if (data.success) document.getElementById(`test_row_${id}`).remove();
        else alert(data.error || 'The test could not be deleted.');
    } catch (e) { alert('The test could not be deleted.'); }
}

function openEditModal(id, title) {
    window.location.href = `/admin/tests/${id}/edit`;
}

function performSearchInline() {
    const q = document.getElementById('searchInput').value.toLowerCase().trim();
    document.querySelectorAll('.test-row').forEach(row => {
        const titleEl = row.querySelector('p');
        const title = (row.dataset.title || (titleEl ? titleEl.textContent : '') || '').toLowerCase();
        row.classList.toggle('tt-row-hidden', !(!q || title.includes(q)));
    });
}
document.getElementById('searchInput').addEventListener('keydown', e => {
    if (e.key === 'Enter') performSearchInline();
});

(function(){
    var tip=document.getElementById('globalTooltip');
    document.addEventListener('mouseover',function(e){
        var el=e.target.closest('[data-tip]');
        if(!el){tip.classList.remove('tt-tooltip-visible');return;}
        tip.textContent=el.dataset.tip;
        tip.classList.add('tt-tooltip-visible');
    });
    document.addEventListener('mousemove',function(e){
        if(!tip.classList.contains('tt-tooltip-visible'))return;
        var x=e.clientX+14,y=e.clientY-44;
        if(x+320>window.innerWidth)x=e.clientX-334;
        if(y<0)y=e.clientY+14;
        tip.style.left=x+'px';tip.style.top=y+'px';
    });
    document.addEventListener('mouseout',function(e){
        if(!e.relatedTarget||!e.relatedTarget.closest('[data-tip]'))tip.classList.remove('tt-tooltip-visible');
    });
})();

function openSearchModal() {
  document.getElementById('searchModal').classList.add('tt-modal-open');
  setTimeout(() => document.getElementById('searchModalInput').focus(), 50);
}

function closeSearchModal() {
  document.getElementById('searchModal').classList.remove('tt-modal-open');
  document.getElementById('searchModalInput').value = '';
  document.getElementById('searchResults').innerHTML = '<div id="searchEmpty" class="tt-search-empty"><i class="fa-solid fa-magnifying-glass tt-search-empty-icon"></i>Enter search term</div>';
}

// Делегиран listener за динамично генерираните search резултати -
// заменя onclick/onmouseover/onmouseout в generated HTML string-а по-долу.
document.getElementById('searchResults').addEventListener('click', function(e) {
    const item = e.target.closest('.tt-search-result-item');
    if (!item) return;
    closeSearchModal();
    const row = document.getElementById('test_row_' + item.dataset.testid);
    row?.scrollIntoView({behavior:'smooth', block:'center'});
    row?.classList.add('ring-1','ring-purple-500');
});

function runSearch(q) {
  const results = document.getElementById('searchResults');
  if (!q || q.length < 1) {
    results.innerHTML = '<div class="tt-search-empty"><i class="fa-solid fa-magnifying-glass tt-search-empty-icon"></i>Enter search term</div>';
    return;
  }

  const lower = q.toLowerCase();
  const rows = document.querySelectorAll('.test-row');
  const found = [];
  rows.forEach(row => {
    const titleEl = row.querySelector('p');
    const title = titleEl ? titleEl.textContent.trim() : '';
    const dataTitle = row.dataset.title || '';
    if (title.toLowerCase().includes(lower) || dataTitle.includes(lower)) {
      const id = row.id.replace('test_row_', '');
      const level = row.querySelector('.text-blue-400')?.textContent || '';
      found.push({id, title, level});
    }
  });

  if (!found.length) {
    results.innerHTML = '<div class="tt-search-empty"><i class="fa-solid fa-circle-xmark tt-search-empty-icon"></i>No tests found for <strong class="tt-search-noresult-strong">"' + q + '"</strong></div>';
    return;
  }

  results.innerHTML = '<div class="tt-search-count">' + found.length + ' results</div>' +
    found.map(t => `
      <div class="tt-search-result-item" data-testid="${t.id}">
        <div>
          <div class="tt-search-result-title">${t.title}</div>
          <div class="tt-search-result-level">${t.level}</div>
        </div>
        <i class="fa-solid fa-arrow-right tt-search-result-arrow"></i>
      </div>`).join('');
}

// ESC to close
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') closeSearchModal();
});

