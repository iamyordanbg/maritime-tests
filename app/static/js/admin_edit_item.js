// app/static/js/admin_edit_item.js
// Admin Edit Test: бутон „Edit“ на всеки въпрос и отговор — текст, смяна / махане / преместване на снимката.
// Снимките се променят веднага на сървъра (/admin/tests/<id>/questions/<qid>/picture...); текстът се записва с „Save changes“.
// Ползва window.TEST_DATA.id и saveAll() от admin_edit_test.js.
(function () {
    const testId = window.TEST_DATA.id;
    const $ = (id) => document.getElementById(id);
    const modal = $('et-edit-modal');
    const textBox = $('et-edit-text');
    const preview = $('et-edit-preview');
    const msg = $('et-edit-msg');
    const moveTo = $('et-edit-move-to');
    const LETTERS = 'abcdefgh';
    let cur = null;            // { box, qid, wrap | null, oidx }

    const target = () => (cur.wrap ? String(cur.oidx) : 'q');
    const textInput = () => (cur.wrap ? cur.wrap.querySelector('.opt-text') : cur.box.querySelector('.q-text'));
    const pictureOf = (box, wrap) => (wrap ? wrap.querySelector('img.opt-image') : box.querySelector('.et-q-pic img'));
    const bust = (url) => url + (url.includes('?') ? '&' : '?') + 'v=' + Date.now();     // нова снимка на същия адрес не се взема от кеша

    function say(text, isError) {
        msg.textContent = text || '';
        msg.classList.toggle('is-error', !!isError);
    }

    function paintBox(box, pics) {
        const holder = box.querySelector('.et-q-pic');
        holder.textContent = '';
        if (pics.q) {
            const img = document.createElement('img');
            img.src = bust(pics.q); img.alt = 'Image'; img.className = 'rounded-xl max-h-64 border border-slate-700/40';
            holder.appendChild(img);
        }
        box.querySelectorAll('.opt-wrap').forEach((wrap, i) => {
            let img = wrap.querySelector('img.opt-image');
            const url = (pics.options || [])[i];
            if (!url) { if (img) img.remove(); return; }
            if (!img) {
                img = document.createElement('img');
                img.alt = 'Answer image'; img.className = 'opt-image shrink-0';
                wrap.querySelector('.et-edit-btn').before(img);
            }
            img.src = bust(url);
        });
    }

    function refreshPreview() {
        const img = pictureOf(cur.box, cur.wrap);
        preview.textContent = '';
        if (img) {
            const copy = document.createElement('img');
            copy.src = img.src; copy.alt = 'Picture';
            preview.appendChild(copy);
        } else {
            preview.textContent = 'No picture here.';
        }
        $('et-edit-remove').disabled = !img;
        $('et-edit-move').disabled = !img;
        moveTo.disabled = !img;
    }

    function fillMoveTargets() {
        moveTo.textContent = '';
        const add = (value, label) => { const o = document.createElement('option'); o.value = value; o.textContent = label; moveTo.appendChild(o); };
        if (cur.wrap) add('q', 'The question');
        cur.box.querySelectorAll('.opt-wrap').forEach((wrap, i) => {
            if (!cur.wrap || i !== cur.oidx) add(String(i), 'Answer ' + (LETTERS[i] || '?') + ')');
        });
    }

    function open(btn) {
        const box = btn.closest('[data-qidx]');
        const wrap = btn.closest('.opt-wrap');
        const oidx = wrap ? [...box.querySelectorAll('.opt-wrap')].indexOf(wrap) : -1;
        cur = { box, qid: box.dataset.qid, wrap, oidx };
        const number = box.querySelector('.et-item-head p').textContent.replace(':', '').replace('Question', '').trim();
        $('et-edit-title').textContent = wrap ? 'Edit answer ' + (LETTERS[oidx] || '?') + ') of question ' + number : 'Edit question ' + number;
        textBox.value = textInput().value;
        say('');
        $('et-edit-delete-row').hidden = !!wrap;            // „Delete whole question“ е само при Edit на въпроса, не на отговор
        fillMoveTargets();
        refreshPreview();
        modal.hidden = false;
        textBox.focus();
    }

    function close() {
        modal.hidden = true;
        cur = null;
    }

    async function send(path, options) {
        const buttons = modal.querySelectorAll('button');
        buttons.forEach((b) => { b.disabled = true; });
        say('Working…');
        try {
            const res = await fetch('/admin/tests/' + testId + '/questions/' + cur.qid + '/picture' + path, options);
            const data = await res.json();
            if (!res.ok || !data.success) { say(data.error || 'The change was not made.', true); return; }
            paintBox(cur.box, data.pictures);
            say('Picture saved.');
        } catch (e) {
            say('Connection problem. Nothing was changed.', true);
        } finally {
            buttons.forEach((b) => { b.disabled = false; });
            refreshPreview();
        }
    }

    function applyText() {
        const input = textInput();
        const text = textBox.value.replace(/\s*\n\s*/g, ' ').trim();
        if (input.value !== text) input.value = text;
    }

    document.getElementById('questionsContainer').addEventListener('click', (e) => {
        const btn = e.target.closest('.et-edit-btn');
        if (btn) open(btn);
    });
    $('et-edit-choose').addEventListener('click', () => $('et-edit-file').click());
    $('et-edit-file').addEventListener('change', async (e) => {
        const file = e.target.files[0];
        e.target.value = '';
        if (!file) return;
        const form = new FormData();
        form.append('file', file);
        form.append('target', target());
        await send('', { method: 'POST', body: form });
    });
    $('et-edit-remove').addEventListener('click', async () => {
        if (!confirm('Remove this picture?')) return;
        await send('/remove', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ target: target() }) });
    });
    $('et-edit-move').addEventListener('click', async () => {
        await send('/move', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ from: target(), to: moveTo.value }) });
        if (cur && !msg.classList.contains('is-error')) close();         // след успешно преместване показаното е вече на новото място
    });
    function renumber() {
        document.querySelectorAll('#questionsContainer [data-qidx]').forEach((box, i) => {
            box.dataset.qidx = i;
            box.querySelector('.et-item-head p').textContent = 'Question ' + (i + 1) + ':';
        });
    }
    $('et-edit-delete').addEventListener('click', async () => {
        const number = cur.box.querySelector('.et-item-head p').textContent.replace(':', '').trim();
        if (!confirm('Delete ' + number + ' completely from this test? It will not be kept as an empty place, and this cannot be undone.')) return;
        const box = cur.box;
        const buttons = modal.querySelectorAll('button');
        buttons.forEach((b) => { b.disabled = true; });
        say('Working…');
        try {
            const res = await fetch('/admin/tests/' + testId + '/questions/' + cur.qid + '/delete', { method: 'POST' });
            const data = await res.json();
            if (!res.ok || !data.success) { say(data.error || 'The question was not deleted.', true); return; }
            box.remove();
            renumber();
            refreshCorrection();
            close();
        } catch (e) {
            say('Connection problem. Nothing was changed.', true);
        } finally {
            buttons.forEach((b) => { b.disabled = false; });
        }
    });
    $('et-edit-save').addEventListener('click', () => { applyText(); close(); saveAll(); });
    $('et-edit-close').addEventListener('click', close);
    $('et-edit-x').addEventListener('click', close);
    modal.addEventListener('click', (e) => { if (e.target === modal) close(); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !modal.hidden) close(); });
})();
