// app/static/js/common.js
// Споделени помощни функции (CLAUDE.md правило 3 — anti-duplication). Зарежда се от layouts/base.html преди всички
// останали скриптове; страниците викат тези функции вместо да имат собствени копия.

function escapeHtml(value) {
    if (value === null || value === undefined) return '';
    return String(value)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

// Текстът на въпроса за показване: водещата значка (INL / INT / INT/INL или раздел ATON ..., само ако въпросът има `tag`; пълното име е в data-tip: подсказка със забавяне 0,5 сек)
// и самият текст, екраниран. Стилът на значката е .q-tag в css/reading-theme.css.
function qTextHtml(q, text) {
    const title = q.tag_title ? ' data-tip="' + escapeHtml(q.tag_title) + '" aria-label="' + escapeHtml(q.tag_title) + '" tabindex="0"' : '';
    const tag = q.tag ? '<span class="q-tag"' + title + '>' + escapeHtml(q.tag) + '</span>' : '';
    return tag + escapeHtml(text === undefined ? q.question : text);
}

// Показване/скриване на модален слой по id (напр. потвърждение за изтриване на акаунт)
function showOverlay(id) {
    document.getElementById(id).style.display = 'flex';
}
function hideOverlay(id) {
    document.getElementById(id).style.display = 'none';
}

// Изтриване на акаунт — бутонът за потвърждение се подава по id (различен в sidebar-а и в settings страницата)
async function deleteAccount(btnId) {
    const btn = document.getElementById(btnId);
    btn.disabled = true;
    btn.textContent = '...';
    const r = await fetch('/settings/delete-account', { method: 'POST' });
    const d = await r.json();
    if (d.success) {
        window.location.href = '/';
    } else {
        btn.disabled = false;
        btn.textContent = t('Delete');
        alert(d.message || t('Error'));
    }
}

// Следваща грешка в review списък: скролва до нея и я подчертава за кратко. Курсорът е общ (window._reviewMistakeCursor).
function goToNextMistake(containerId, boxSelector) {
    const container = document.getElementById(containerId);
    if (!container) return;
    const mistakeBoxes = Array.from(container.querySelectorAll(boxSelector)).filter(
        box => box.querySelector('.is-wrong')
    );
    if (mistakeBoxes.length === 0) return;  // няма грешки - нищо не прави

    // Explicit undefined проверка: 0 е falsy и 'cursor || -1' би връщал курсора в началото
    const cur = window._reviewMistakeCursor;
    window._reviewMistakeCursor = ((cur === undefined ? -1 : cur) + 1) % mistakeBoxes.length;
    const target = mistakeBoxes[window._reviewMistakeCursor];
    target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    target.style.transition = 'box-shadow 0.3s ease';
    target.style.boxShadow = '0 0 0 1px rgba(244,63,94,0.3)';
    setTimeout(() => { target.style.boxShadow = 'none'; }, 1500);
}

// Изтриване на резултат (админ). redirectUrl — накъде след успех; без него страницата се презарежда.
async function deleteResult(id, redirectUrl) {
    if (!confirm(t('Delete this result?'))) return;
    const res = await fetch(`/admin/results/${id}/delete`, { method: 'POST' });
    const data = await res.json();
    if (!data.success) return;
    if (redirectUrl) window.location.href = redirectUrl;
    else location.reload();
}

// Пагони (райета) на ранг; 0 райета = иконка (клас .lib-rank-zero-icon от css/rank-badge.css)
function stripes(n) {
    if (n === 0) return '<div class="lib-rank-zero-icon">⬟</div>';
    let s = '';
    for (let i = 0; i < n; i++) s += '<div class="stripe" style="width:' + (n === 4 ? 18 : n === 3 ? 16 : n === 2 ? 14 : 12) + 'px"></div>';
    return s;
}

// Връщане към избора на отдел (deck/engine) в library и demo
function hideDept() {
    // library: the whole Maritime/tonnage/department flow; demo page: only the department cards
    const flow = document.getElementById('libFlow') || document.getElementById('deptSelect');
    flow.style.display = 'block';
    document.getElementById('deckDept').style.display = 'none';
    document.getElementById('engineDept').style.display = 'none';
}

// Брояч за показване: има ли число — показва се то; няма харесвания/коментари/споделяния = истинска нула (одобрено от потребителя).
function countText(v) {
    return Number.isFinite(v) ? String(v) : '0';
}

// +1 на брояч в елемент: от текущото число, а при празен брояч — от 0 (нула е истинска нула, не „N/A").
function incrementCounter(el) {
    const n = parseInt(el.textContent, 10);
    el.textContent = (Number.isFinite(n) ? n : 0) + 1;
}

// Разстояние между колоните на grid/flex: "normal" в CSS означава без разстояние.
function columnGapPx(el) {
    const g = getComputedStyle(el).columnGap;
    return g === 'normal' ? 0 : parseFloat(g);
}

// Навигация към адрес (за data-on-click вместо inline onclick="window.location=...")
function goTo(url) {
    window.location = url;
}
