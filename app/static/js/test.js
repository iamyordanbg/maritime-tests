// Test страница - извлечена логика (виж app/templates/user/test.html
// за window.TEST_DATA данните, подавани от Jinja)

// ==== Anti-copy защита (само в mainContent зоната) ====
// Блокира copy/cut/десен бутон (context menu) в тестовата зона - обичайните
// начини потребителят да копира текст. Не блокира глобално цялата страница
// (напр. header/sidebar остават нормални за copy, ако там има нужда).
document.addEventListener('DOMContentLoaded', function () {
    const area = document.getElementById('mainContent');
    if (!area) return;
    ['copy', 'cut', 'contextmenu'].forEach(function (evt) {
        area.addEventListener(evt, function (e) { e.preventDefault(); });
    });
});

// ==== Основна логика (реклами, рендериране на въпроси, отговори,
// прогресивно зареждане, изпращане на теста) ====



let totalQuestions = window.TEST_DATA.totalQuestions;          // in the page; changed only by replaceQuestions()

// Fills the upgrade card (js/upgrade-ad.js) in the ad slots of every 10th question.
// data-ad-loaded marks the slots already handled, so the progressive rendering does not fill a slot twice.
function loadAdsForNewSlots() {
    document.querySelectorAll('.ad-slot:not([data-ad-loaded])').forEach(slot => {
        slot.setAttribute('data-ad-loaded', '1');
        fillUpgradeAd(slot.querySelector('.ad-slot-body'), window.TEST_DATA.upgradePlans, window.TEST_DATA.upgradeUrl);
    });
}
loadAdsForNewSlots();
const testId = window.TEST_DATA.testId;
const isDemo = window.TEST_DATA.isDemo;
const startTime = Date.now();

// Плавно появяване на страницата
document.addEventListener('DOMContentLoaded', function() {
    setTimeout(() => {
        document.getElementById('mainContent').style.opacity = '1';
    }, 50);
});

// answers[qId] = oIdx — директно по qId, без индекси
const answers = {};

// Пълните данни за ВСИЧКИ въпроси — един JSON блок (евтино за парсване,
// дори при 700+ въпроса), използва се и за optionsMap, и за progressive
// rendering-а на въпросите извън първите 12, рендерирани от сървъра.
const allQuestions = window.TEST_DATA.allQuestions;
const INITIAL_RENDERED = window.TEST_DATA.initialRendered;
const isFreePlanJs = window.TEST_DATA.isFreePlanJs;
const isShuffleJs = window.TEST_DATA.isShuffleJs;

const optionsMap = {};
allQuestions.forEach(q => { optionsMap[q.id] = q.options; });

// Questions that are in the page but are not asked (All Mistakes: js/choose-questions.js).
const leftOut = new Set();
function askedQuestions() { return leftOut.size ? allQuestions.filter(q => !leftOut.has(q.id)) : allQuestions; }

// Строи HTML-а за 1 въпрос (индекс i е 0-based, глобален в целия тест) —
// точно същата разметка като Jinja цикъла по-горе, вкл. рекламния слот
// на всеки 10-ти въпрос за free план.
function buildQuestionHtml(q, i) {
    let html = '';
    const loopIndex = i + 1;
    if (loopIndex > 1 && loopIndex % 10 === 1 && isFreePlanJs) {
        html += `
        <div class="ad-slot" id="ad-slot-${loopIndex}">
            <p>${t('Advertisement')}</p>
            <div class="ad-slot-body"></div>
        </div>`;
    }

    const qLabel = window.questionNumber ? window.questionNumber(q.id) : isShuffleJs || window.MISTAKES_CHOICE ? q.id : loopIndex;          // questions that come and go keep their own number
    let imgHtml = '';
    if (q.image) {
        imgHtml = `
            <div class="mt-3">
                <img src="${escapeHtml(q.image)}" alt="Question image" class="q-image rounded-xl mx-auto border border-slate-700/40 transition" loading="lazy" onclick="toggleLightbox(this.src, this)">
            </div>`;
    }

    let optsHtml = '';
    q.options.forEach((opt, oIdx) => {
        const optText = (typeof opt === 'string') ? opt : opt.text;
        const optLetter = String.fromCharCode(65 + oIdx); // 0->A, 1->B, ...
        optsHtml += `
                <label class="opt-label flex items-center gap-4 bg-[#1C2541]/40 rounded-xl p-4 text-[15px] font-medium text-slate-300 cursor-pointer transition" id="lbl_${q.id}_${oIdx}">
                    <input type="radio" name="q_${i}" value="${oIdx}" data-qidx="${i}" data-qid="${q.id}" data-oidx="${oIdx}" onchange="onAnswer(this)" style="position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0">
                    <span class="flex items-center justify-center opt-letter rr-letter font-bold shrink-0">${optLetter}</span>
                    ${optionBodyHtml(escapeHtml(optText), opt)}
                </label>`;
    });

    html += `
        <div class="bg-[#1C2541]/60 border border-slate-700/40 rounded-2xl p-8 space-y-3" id="qbox_${i}">${window.questionTools ? window.questionTools(q) : ''}
            <p class="text-white text-[17px] font-bold leading-relaxed">
                <span class="rr-qnum">#${qLabel}</span> ${escapeHtml(q.question)}
            </p>${imgHtml}
            <div class="rr-divider" aria-hidden="true"></div>
            <div class="space-y-2 rr-answers" style="margin-top:20px">${optsHtml}
            </div>
        </div>`;
    return html;
}

// Прогресивно добавя останалите въпроси (извън първите 12) на партиди от
// по 25, всяка партида в свободното време на браузъра (requestIdleCallback),
// за да не блокира main thread-а наведнъж — точно тук беше 7-сек фризът.
// Index of the next question that is not in the page yet (shared by the idle batches and by renderUpTo)
let nextRenderIdx = INITIAL_RENDERED;

function renderUpTo(lastIdx) {
    // Puts the questions up to lastIdx (inclusive) into the page at once - "one question at a time" needs the shown one to exist.
    const container = document.getElementById('questionsContainer');
    const from = nextRenderIdx, end = Math.min(lastIdx, allQuestions.length - 1);
    let html = '';
    while (nextRenderIdx <= end) {
        html += buildQuestionHtml(allQuestions[nextRenderIdx], nextRenderIdx);
        nextRenderIdx++;
    }
    if (html) { container.insertAdjacentHTML('beforeend', html); loadAdsForNewSlots(); paintAnswers(from, nextRenderIdx); }
}

// Shows the given answers of questions that have just come into the page (a test that goes on, other questions in the page).
function paintAnswers(from, to) {
    for (let i = from; i < to; i++) {
        const id = allQuestions[i].id;
        if (answers[id] === undefined) continue;
        const radio = document.querySelector(`#lbl_${id}_${answers[id]} input`);
        if (radio) radio.checked = true;
        showChosen(id);
    }
}

// Puts other questions into the page, in place; idx = the one to stand on. stay: that question is on the screen now and stays there as it is, only the ones around it change.
function replaceQuestions(list, idx, stay) {
    const first = stay && document.getElementById(`lbl_${list[idx].id}_0`);
    const card = first && first.closest('[id^="qbox_"]');
    allQuestions.splice(0, allQuestions.length, ...list);
    totalQuestions = list.length;
    list.forEach(q => { optionsMap[q.id] = q.options; });
    document.getElementById('questionsContainer').innerHTML = '';
    nextRenderIdx = 0;
    renderUpTo(idx + 5);
    if (card) {
        document.getElementById('qbox_' + idx).replaceWith(card);
        card.id = 'qbox_' + idx;
        card.querySelectorAll('input[type="radio"]').forEach(r => { r.name = 'q_' + idx; r.dataset.qidx = idx; });
    }
    renderRemainingQuestions();
    updateProgress();
    if (card && !isSingle()) return;          // reading-prefs.js keepQuestionInPlace
    if (isSingle()) showSingle(idx);
    else if (idx) document.getElementById('qbox_' + idx).scrollIntoView({ block: 'center' });
    else window.scrollTo(0, 0);
}

function renderRemainingQuestions() {
    const total = allQuestions.length;
    const BATCH_SIZE = 25;

    function renderBatch() {
        if (nextRenderIdx < total) renderUpTo(nextRenderIdx + BATCH_SIZE - 1);
        if (nextRenderIdx < total) scheduleNextBatch();
    }

    function scheduleNextBatch() {
        if ('requestIdleCallback' in window) {
            requestIdleCallback(renderBatch, { timeout: 200 });
        } else {
            setTimeout(renderBatch, 16);
        }
    }

    if (nextRenderIdx < total) scheduleNextBatch();
}
document.addEventListener('DOMContentLoaded', renderRemainingQuestions);
document.addEventListener('DOMContentLoaded', updateProgress);

function onAnswer(radio) {
    const qId = parseInt(radio.dataset.qid);
    const oIdx = parseInt(radio.dataset.oidx);
    if (isDemo && !demoAllowsAnswer(qId)) { radio.checked = false; return; }      // demo-limit.js: лимит на демото
    answers[qId] = oIdx;
    updateProgress();
    showChosen(qId);
    if (isSingle()) updateSingleNav();
    if (isDemo) demoAfterAnswer();
}

// ==== Correct answer shown right after the choice (setting "Correct answer": shown at once / hidden until the end) ====
let testSubmitted = false;
let answersSeen = false;          // a correct answer was shown while solving: the run is not counted in the scale of Home (services/readiness.py)

function revealOn() {
    return !!(window._testPrefs && window._testPrefs.reveal_answers) && !testSubmitted;
}

// A chosen answer gets one colour: green / red when the correct answers are shown at once, otherwise the colour of a choice. Never one after the other.
function showChosen(qId) {
    if (revealOn()) revealQuestion(qId);
    else highlightSelected(qId, answers[qId]);
}

function lockQuestion(qId, locked) {
    optionsMap[qId].forEach((opt, oIdx) => {
        const radio = document.querySelector(`#lbl_${qId}_${oIdx} input[type="radio"]`);
        if (radio) radio.disabled = locked;
    });
}

// Colours the question: the correct answer green, a wrong chosen answer red, the rest neutral - and locks the choice.
function revealQuestion(qId) {
    if (isDemo && !demoKnowsCorrect(qId)) {          // demo-limit.js: the page has no correct answers, it asks for this one
        lockQuestion(qId, true);          // no colour and no other choice until it comes
        demoLoadCorrect(qId).then(known => withoutFading(() => { if (known && revealOn()) revealQuestion(qId); else unrevealQuestion(qId); }));          // js/reading-prefs.js
        return;
    }
    answersSeen = true;
    const opts = optionsMap[qId] || [];
    const chosen = answers[qId];
    opts.forEach((opt, oIdx) => {
        const lbl = document.getElementById(`lbl_${qId}_${oIdx}`);
        if (!lbl) return;
        lbl.className = 'opt-label flex items-center gap-3 rounded-lg p-3.5 text-[15px] transition';
        lbl.style.cssText = '';
        if (opt.isCorrect) lbl.classList.add('is-correct', 'text-slate-200', 'font-bold');
        else if (chosen === oIdx) lbl.classList.add('is-wrong', 'text-slate-200');
        else lbl.classList.add('is-neutral', 'text-slate-500');
    });
    lockQuestion(qId, true);
}

// The setting was switched off (or the answer is only chosen): unlock the question and show the normal "chosen" look again.
function unrevealQuestion(qId) {
    lockQuestion(qId, false);
    if (answers[qId] !== undefined) highlightSelected(qId, answers[qId]);
}

function syncReveal() {
    if (testSubmitted) return;
    const on = revealOn();
    Object.keys(answers).forEach(k => { const qId = parseInt(k); if (on) revealQuestion(qId); else unrevealQuestion(qId); });
}

// ==== "One question at a time" (setting "How the questions are shown"): one question card in the page, Back / Next below ====
let singleIdx = 0;

function isSingle() {
    return !!(window._testPrefs && window._testPrefs.test_layout === 'single');
}

// Back / Next always move ONE question (also over the answered ones). Only the Check button (and the finish after the last answer) sends the person
// to the first question that is still unanswered (see submitTest).
function updateSingleNav() {
    const back = document.getElementById('singleBack');
    if (back) back.style.visibility = singleIdx === 0 ? 'hidden' : 'visible';
    const next = document.getElementById('singleNext');
    if (next) next.style.visibility = singleIdx >= totalQuestions - 1 ? 'hidden' : 'visible';
}

function showSingle(i) {
    i = Math.max(0, Math.min(i, totalQuestions - 1));
    renderUpTo(i);
    singleIdx = i;
    document.querySelectorAll('#mainContent .q-active').forEach(el => el.classList.remove('q-active'));
    const box = document.getElementById('qbox_' + i);
    if (box) {
        box.classList.add('q-active');
        const prev = box.previousElementSibling;
        if (prev && prev.classList.contains('ad-slot')) prev.classList.add('q-active');     // the ad slot of every 10th question goes with it
    }
    updateSingleNav();
    window.scrollTo(0, 0);
}

function singleNext() { if (singleIdx < totalQuestions - 1) showSingle(singleIdx + 1); }
function singlePrev() { if (singleIdx > 0) showSingle(singleIdx - 1); }

function applyLayout() {
    const main = document.getElementById('mainContent');
    if (!main) return;
    const single = isSingle();
    const was = main.classList.contains('single-q');
    if (single && !was) {
        const start = getCurrentTopQuestionIndex();
        main.classList.add('single-q');
        showSingle(start);
    } else if (!single && was) {
        main.classList.remove('single-q');
        document.querySelectorAll('#mainContent .q-active').forEach(el => el.classList.remove('q-active'));
    }
}

// ==== Keyboard навигация: Space = пропуска 2 въпроса напред (page-turn),
// 'S'/ArrowDown = 1 въпрос напред. Ако въпросът, който в момента е на
// върха (под хедъра), е ВСЕ ОЩЕ неотговорен, скролът НЕ преминава напред
// - целият тест просто "отказва" да продължи и остава на същия въпрос,
// докато потребителят не отговори. (Предишен опит с CSS position:sticky
// на единичен елемент изглеждаше счупен - въпросът стоеше като отделна
// плаваща кутия, докато всичко друго се движеше около него независимо.
// Сега няма никакъв специален CSS трик - просто скролираме или НЕ.) ====

function isQuestionAnswered(idx) {
    const q = allQuestions[idx];
    return !!(q && answers[q.id] !== undefined);
}

function getCurrentTopQuestionIndex() {
    // Намира индекса на въпроса, чиято горна граница е най-близо до/под
    // хедъра (header-ът е ~78px sticky зона в test.html).
    const headerOffset = 90;
    let closestIdx = 0;
    let closestDist = Infinity;
    for (let i = 0; i < totalQuestions; i++) {
        const el = document.getElementById('qbox_' + i);
        if (!el) continue;
        const top = el.getBoundingClientRect().top;
        const dist = Math.abs(top - headerOffset);
        if (top <= headerOffset + 60 && dist < closestDist) {
            closestDist = dist;
            closestIdx = i;
        }
    }
    return closestIdx;
}

function navigateQuestions(step) {
    const currentIdx = getCurrentTopQuestionIndex();
    if (!isQuestionAnswered(currentIdx)) {
        // Неотговорен - тестът "отказва" да продължи напред, само
        // подравнява СЪЩИЯ въпрос точно под хедъра (леко "друсване"
        // напомняне, ако вече е там).
        const el = document.getElementById('qbox_' + currentIdx);
        if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
        return;
    }
    const targetIdx = Math.min(currentIdx + step, totalQuestions - 1);
    const targetEl = document.getElementById('qbox_' + targetIdx);
    if (targetEl) targetEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function handleTestKeydown(e) {
    // БЪГ ФИКС: преди тук СЯКА INPUT-фокусирана ситуация блокираше
    // навигацията - но radio бутоните (отговорите) СА <input> елементи и
    // ЗАПАЗВАТ фокус след клик. Резултат: веднага след като отговориш на
    // въпрос (най-честия момент да искаш да продължиш напред), Space/S
    // НЕ работеха изобщо - фокусът е върху скрития radio input. Сега
    // блокираме само за РЕАЛНИ text-въвеждащи полета (textarea, text
    // input), не за radio/checkbox.
    const ae = document.activeElement;
    const isTypingContext = ae && (ae.tagName === 'TEXTAREA' ||
        (ae.tagName === 'INPUT' && ae.type !== 'radio' && ae.type !== 'checkbox'));
    if (isTypingContext) return;
    if (isSingle()) {
        // the simulator keys: A / left arrow = Back, D / right arrow = Continue (physical keys, so they work with a Bulgarian keyboard too)
        if (e.code === 'KeyD' || e.code === 'ArrowRight' || e.code === 'Space' || e.code === 'KeyS' || e.code === 'ArrowDown') { e.preventDefault(); singleNext(); }
        else if (e.code === 'KeyA' || e.code === 'ArrowLeft' || e.code === 'KeyW' || e.code === 'ArrowUp') { e.preventDefault(); singlePrev(); }
        return;
    }
    if (e.code === 'Space') {
        e.preventDefault();
        navigateQuestions(2);
    } else if (e.code === 'KeyS' || e.key === 'ArrowDown') {
        e.preventDefault();
        navigateQuestions(1);
    }
}
document.addEventListener('keydown', handleTestKeydown);

function highlightSelected(qId, oIdx) {
    const opts = optionsMap[qId] || [];
    const normalClass = 'opt-label flex items-center gap-4 bg-[#1C2541]/40 rounded-xl p-4 text-[15px] font-medium text-slate-300 cursor-pointer transition';
    // Същият деликатен пастелен подход като в Simulator - редa леко
    // тонира с интензитета от слайдера (0-10), без ярка рамка около него.
    // На Light/White бледият виолет почти не се вижда на светъл фон + бял
    // текст е нечетим там - топъл кехлибарен акцент + тъмен текст вместо.
    const hi = window._highlightIntensity !== undefined ? window._highlightIntensity : 5;
    const rowOpacity = (0.02 + (hi / 10) * 0.28).toFixed(3);
    const mainEl = document.getElementById('mainContent');
    const theme = mainEl ? mainEl.dataset.theme : DEFAULT_PREFS.theme;
    const isLightish = theme === 'light' || theme === 'white' || theme === 'ink';
    const selectedBg = theme === 'white' ? `rgba(37,99,235,${rowOpacity})` : isLightish ? `rgba(180,83,9,${rowOpacity})` : `rgba(167,139,250,${rowOpacity})`;
    const selectedTextColor = isLightish ? (theme === 'white' ? '#0a0a0a' : theme === 'ink' ? '#4a3c28' : '#3d2c1a') : '#ffffff';
    // !important - иначе theme CSS правилото за .opt-label фон/цвят
    // (важи за ВСИЧКИ бутони на Light/White) засенчва обикновен inline style
    const selectedStyle = `background:${selectedBg} !important;color:${selectedTextColor} !important`;
    // Директен достъп по ID (мигновен), не сканиране на целия документ —
    // при голям тест (768+ въпроса) querySelectorAll на всеки клик натрупваше
    // прогресивно забавяне; getElementById е постоянна скорост, без значение
    // от размера на теста.
    for (let i = 0; i < opts.length; i++) {
        const lbl = document.getElementById(`lbl_${qId}_${i}`);
        if (!lbl) continue;
        if (i === oIdx) {
            lbl.className = 'opt-label flex items-center gap-4 rounded-xl p-4 text-[15px] font-medium cursor-pointer transition font-bold';
            lbl.style.cssText = selectedStyle;
        } else {
            lbl.className = normalClass;
            lbl.style.cssText = '';
        }
    }
}

function updateProgress() {
    const count = Object.keys(answers).length, asked = askedQuestions().length;
    document.getElementById('answeredCount').textContent = `${count} / ${asked}`;

    // Submit бутонът е бледо/неактивно оцветен (visual "not ready" карта),
    // докато НЕ всички въпроси са отговорени; активира се в пастелен
    // зелен, само щом ВСИЧКИ са отговорени - огледално на finishExamBtn
    // логиката в simulator.js (СЪЩИЯ принцип, не дублирана произволно -
    // и двете места пастелно зелено вместо плътен bg-emerald-500).
    const allAnswered = asked > 0 && count >= asked;
    document.getElementById('singleFinish').classList.toggle('is-ready', allAnswered);          // css/test-single.css
    // Бутонът в хедъра и този под последния въпрос са синхронизирани (клас js-submit-btn).
    document.querySelectorAll('.js-submit-btn').forEach(submitBtn => {
        if (allAnswered) {
            submitBtn.className = 'js-submit-btn font-black py-2 px-5 rounded-lg text-[12px] uppercase tracking-wider transition shadow-md cursor-pointer';
            submitBtn.style.cssText = 'background:rgba(52,211,153,0.22);color:#34d399;border:1px solid rgba(52,211,153,0.4)';
        } else {
            submitBtn.className = 'js-submit-btn font-black py-2 px-5 rounded-lg text-[12px] uppercase tracking-wider transition shadow-md cursor-not-allowed';
            submitBtn.style.cssText = 'background:rgba(16,185,129,0.05);color:rgba(52,211,153,0.3);border:1px solid rgba(16,185,129,0.1)';
        }
    });
}

function setSubmitBtns(disabled, html) {
    document.querySelectorAll('.js-submit-btn').forEach(b => { b.disabled = disabled; b.innerHTML = html; });
}

async function submitTest() {
    const asked = askedQuestions();
    if (!asked.length) return;          // everything is switched off
    const unanswered = asked.length - Object.keys(answers).length;
    if (unanswered > 0) {
        // Намери първия неотговорен въпрос и скролни до него
        const qIds = allQuestions.map(q => q.id);
        let firstUnansweredIdx = -1;
        for (let i = 0; i < qIds.length; i++) {
            if (answers[qIds[i]] === undefined && !leftOut.has(qIds[i])) {
                firstUnansweredIdx = i;
                break;
            }
        }
        if (firstUnansweredIdx !== -1) {
            if (isSingle()) showSingle(firstUnansweredIdx);
            const target = document.getElementById('qbox_' + firstUnansweredIdx);
            if (target) {
                target.scrollIntoView({ behavior: 'smooth', block: 'center' });
                target.style.transition = 'box-shadow 0.3s ease';
                target.style.boxShadow = '0 0 0 2px #E8A020';
                setTimeout(() => { target.style.boxShadow = 'none'; }, 2000);
            }
        }
        return;
    }

    if (isDemo) { demoFinish(); return; }      // всичко е отговорено, но в демото няма оценка и нищо не се праща — предлага се абонамент

    setSubmitBtns(true, '<i class="fa-solid fa-spinner fa-spin mr-1"></i> Checking...');

    try {
        // Нормализирай ключовете
        const payload = {};
        Object.entries(answers).forEach(([k, v]) => { payload[String(k)] = v; });
        const duration = Math.round((Date.now() - startTime) / 1000) + (window.EARLIER_SECONDS || 0);      // a test that goes on (js/test-progress.js)

        // Прати ID-тата на заредените въпроси
        const questionIds = asked.map(q => q.id);

        const submitUrl = `/test/${testId}/submit`;
        const res = await fetch(submitUrl, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                answers: payload,
                question_ids: questionIds,
                test_type: window.TEST_DATA.testType,
                duration: duration,
                revealed: answersSeen,
                part_round: window.TEST_DATA.partRound          // a part of a split test
            })
        });
        // БЪГ ФИКС: преди тук изобщо не се проверяваше res.ok/data.error -
        // при грешка (403 quota, 500 и т.н.) кодът продължаваше все едно
        // резултатът е успешен, показвайки "undefined%"/NaN, БЕЗ реален
        // запис в базата (нито история, нито брояч). Сега - същата защита
        // като в simulator.html.
        if (!res.ok) {
            let errText = '';
            try { errText = await res.text(); } catch (_) {}
            throw new Error(`HTTP ${res.status}: ${errText.slice(0, 300)}`);
        }
        const data = await res.json();
        if (data.error) {
            throw new Error(data.message || data.error);
        }

        testSubmitted = true;
        // Оцвети всеки въпрос директно по qId
        Object.keys(optionsMap).forEach(qIdStr => {
            const qId = parseInt(qIdStr);
            const opts = optionsMap[qId];
            const selectedOIdx = (answers[qId] !== undefined) ? answers[qId] : null;

            opts.forEach((opt, oIdx) => {
                const label = document.getElementById(`lbl_${qId}_${oIdx}`);
                if (!label) return;

                const radio = label.querySelector('input[type="radio"]');
                if (radio) radio.disabled = true;

                const isSelected = (selectedOIdx === oIdx);
                const isCorrect = opt.isCorrect;

                label.className = 'opt-label flex items-center gap-3 rounded-lg p-3.5 text-[15px] transition';

                if (isCorrect && isSelected) {
                    label.classList.add('is-correct', 'text-slate-200', 'font-bold');
                    label.style.background = 'rgba(16,185,129,var(--hi-opacity,0.16))';
                } else if (!isCorrect && isSelected) {
                    label.classList.add('is-wrong', 'text-slate-200');
                    label.style.background = 'rgba(244,63,94,var(--hi-opacity,0.16))';
                } else {
                    label.classList.add('is-neutral', 'text-slate-500');
                    label.style.background = 'rgba(11,19,43,0.4)';
                }
            });
        });

        const answered = Object.keys(answers).length;
        const wrong = answered - data.score;
        const skipped = asked.length - answered;

        const icon = document.getElementById('resultIcon');
        const title = document.getElementById('resultTitle');

        if (data.passed) {
            icon.className = 'dn-icon pass';
            icon.textContent = '\u2713';
            title.textContent = t('PASSED');
            title.className = 'rs-title rs-pass';
        } else {
            icon.className = 'dn-icon fail';
            icon.textContent = '\u2715';
            title.textContent = t('FAILED');
            title.className = 'rs-title rs-fail';
        }

        const scoreEl = document.getElementById('resultScore');
        scoreEl.textContent = `${data.percent}%`;
        scoreEl.className = 'rs-score ' + (data.passed ? 'rs-pass' : 'rs-fail');

        document.getElementById('resultStats').innerHTML = `
            <div>${t('Answered:')} <b>${answered}</b> ${t('of')} <b>${asked.length}</b></div>
            <div><span class="rs-pass">\u2713 ${t('Correct:')} ${data.score}</span>
               &nbsp;|&nbsp;
               <span class="rs-fail">\u2717 ${t('Wrong:')} ${wrong}</span>
               &nbsp;|&nbsp;
               <span class="rs-muted">${t('Skipped:')} ${skipped}</span></div>
            <div class="rs-small">${t('Minimum 90% to pass')}</div>
        `;

        document.getElementById('resultModal').classList.remove('hidden');
        // Demo - скриваме бутона към история
        const histBtn = document.getElementById('historyBtn');
        if (histBtn && isDemo) histBtn.style.display = 'none';
        // 'Виж Грешките' води към /result/<id> (result_review.html) - СЪЩАТА
        // страница, която вече показва пълния преглед на решения тест със
        // "Go to first/next mistake" бутона в хедъра (mistakeBtn). result_id
        // не е известен ПРЕДИ submit-а, затова се сетва тук, динамично, от
        // реалния отговор на сървъра - не статичен Jinja линк в темплейта.
        const viewMistakesBtn = document.getElementById('viewMistakesBtn');
        if (viewMistakesBtn && data.result_id) {
            viewMistakesBtn.href = `/result/${data.result_id}`;
        }
        // БЪГ ФИКС: преди тук submitBtn се re-enable-ваше дори при УСПЕШЕН
        // submit - тестът вече е приключен и записан, няма легитимна
        // причина бутонът да е кликаем отново. Реален случай: потребител
        // (browser back-button / bfcache restore на страницата след
        // навигация към резултата) е успял да кликне отново активния
        // бутон и е създал 2-3 идентични дублирани TestResult записа за
        // ЕДИН И СЪЩ решен тест. Бутонът остава disabled - модалът вече
        // показва резултата, "Назад"/"Виж Грешките" са единствените
        // следващи стъпки.

    } catch(e) {
        setSubmitBtns(false, '<i class="fa-solid fa-check-circle mr-1"></i> Check');
        if (isDemo) {
            // Demo режим - показваме popup за регистрация
            const overlay = document.createElement('div');
            overlay.id = 'demoRegPopup';
            overlay.style.cssText = 'position:fixed;inset:0;z-index:99999;display:flex;align-items:center;justify-content:center';
            overlay.innerHTML = `
                <div style="background:#0d1f35;border:1px solid rgba(232,160,32,0.3);border-radius:20px;padding:36px 32px;max-width:420px;width:90%;text-align:center;box-shadow:0 30px 80px rgba(0,0,0,0.6)">
                    <div style="width:64px;height:64px;background:rgba(232,160,32,0.15);border-radius:16px;display:flex;align-items:center;justify-content:center;margin:0 auto 20px;font-size:30px">🔒</div>
                    <h2 style="color:#fff;font-size:22px;font-weight:700;margin:0 0 10px">${t('Sign up for free')}</h2>
                    <p style="color:rgba(255,255,255,0.55);font-size:16px;line-height:1.6;margin:0 0 24px">${t('To see the correct answers, your result and your history — create a free account. It takes less than a minute.')}</p>
                    <div style="display:flex;flex-direction:column;gap:10px">
                        <a href="/register" style="background:#e8a020;color:#071a2e;border:none;border-radius:10px;padding:13px 24px;font-size:16px;font-weight:700;text-decoration:none;display:block">
                            Sign up for free →
                        </a>
                        <a href="/login" style="background:rgba(255,255,255,0.07);color:rgba(255,255,255,0.7);border:1px solid rgba(255,255,255,0.1);border-radius:10px;padding:11px 24px;font-size:15px;font-weight:600;text-decoration:none;display:block">
                            I already have an account
                        </a>
                        <button onclick="document.getElementById('demoRegPopup').remove()" style="background:none;border:none;color:rgba(255,255,255,0.3);font-size:14px;cursor:pointer;padding:6px">
                            Close
                        </button>
                    </div>
                </div>`;
            document.body.appendChild(overlay);
            overlay.addEventListener('click', function(e) {
                if (e.target === overlay) overlay.remove();
            });
        } else {
            alert(t('Submission error:') + ' ' + (e && e.message ? e.message : e) + '\n\n' + t('Please copy this message and send it to us for diagnosis.'));
        }
    }
}

// ==== Настройки за четене - в споделения app/static/js/reading-prefs.js
// (зареден СЛЕД този файл в test.html) ====

// Извиква се от applyPrefs() (reading-prefs.js) след всяка промяна на
// настройките - ако вече има избран отговор на видим въпрос, преоцвети
// го веднага с новия highlight intensity (без да чака нов клик).
let painted = '';
window.onPrefsApplied = function (prefs) {
    const look = [prefs.theme, prefs.highlight_intensity, prefs.reveal_answers].join();          // the other settings do not change the answers
    if (look !== painted) syncReveal();        // every given answer in its colour: a plain choice, or the correct answers (setting "Correct answer")
    painted = look;
    applyLayout();       // the questions as a strip / one at a time (setting "How the questions are shown")
    if (window.applyQuestionOrder) window.applyQuestionOrder(prefs);        // js/question-order.js
};

// Image viewer (toggleLightbox/closeImgModal/drag): js/image-lightbox.js
