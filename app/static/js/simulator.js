// Simulator страница - извлечена логика (виж app/templates/user/simulator.html за window.SIMULATOR_DATA)
// Reading Settings панелът (theme/font/highlight/brightness/weight) вече
// живее в споделения app/static/js/reading-prefs.js (зареден СЛЕД този
// файл в simulator.html) - тук остава само hook-ът за симулатор-специфичното
// довършително действие (преизчертаване на текущия въпрос).

document.addEventListener('DOMContentLoaded', function () {
    const area = document.getElementById('simContent');
    if (!area) return;
    ['copy', 'cut', 'contextmenu'].forEach(function (evt) {
        area.addEventListener(evt, function (e) { e.preventDefault(); });
    });
});

// Извиква се от applyPrefs() (reading-prefs.js) след всяка промяна на
// настройките - ако вече има изобразени отговори, преизчертай ги веднага
// с новата интензивност/шрифт (без да чакаш следваща смяна на въпрос).
window.onPrefsApplied = function (prefs) {
    if (typeof currentIdx !== 'undefined' && typeof questions !== 'undefined' && questions[currentIdx]) {
        renderQuestion(currentIdx, true);
    }
};

// ==== ДИНАМИЧНА ШИРИНА НА КАРТАТА (спрямо РЕАЛНАТА ширина на монитора,
// не фиксирани пиксели) - потребителят поиска кодът да ЧЕТЕ ширината на
// екрана и от там да смята нужната ширина, вместо hardcode-нато число.
// Съотношението 42% е избрано на база 807px/1920px (Full HD) - запазено
// като процент, така изгледа остава пропорционален на ВСЯКА резолюция.
// min/max границите пазят картата четима на много малки/много големи
// монитори (напр. телефон или 4K).
function applyResponsiveCardWidth() {
    const wrap = document.getElementById('questionCardWrap');
    if (!wrap) return;
    const screenWidth = window.innerWidth;
    // +10% по искане - при по-дълги отговори (3-4 реда всеки) картата
    // понякога се отрязваше на долу към бутоните (Back/Continue/End Exam) -
    // по-широка карта = по-къси редове = по-малко вертикално препъляне.
    let target = screenWidth * 0.462;
    target = Math.max(462, Math.min(1100, target));  // не по-тясно от 462px, не по-широко от 1100px
    wrap.style.maxWidth = target + 'px';
}
applyResponsiveCardWidth();
window.addEventListener('resize', applyResponsiveCardWidth);

const testId = window.SIMULATOR_DATA.testId;
// BG tests use the slim card layout on every screen size (templates/user/simulator.html, css/simulator-bg.css).
const isBgTest = document.getElementById('simContent').dataset.admin === 'BG';
function isBgSim() { return isBgTest; }
// the soft hyphens (word breaks) are only for phones: on a wide card the words are not broken
const phoneQuery = window.matchMedia('(max-width: 767px)');
function isPhoneBg() { return isBgTest && phoneQuery.matches; }
phoneQuery.addEventListener('change', function () { if (isBgTest) renderQuestion(currentIdx, true); });
const isDemo = window.SIMULATOR_DATA.isDemo;
const totalQuestions = window.SIMULATOR_DATA.totalQuestions;
const questions = window.SIMULATOR_DATA.questions;
const answers = {};  // { qId: oIdx }
let currentIdx = 0;
let timerInterval = null;
const EXAM_SECONDS = window.SIMULATOR_DATA.minutes * 60;   // от app/services/plans.py: SIMULATOR
let secondsLeft = EXAM_SECONDS;
let examFinished = false;

// Fade in
document.addEventListener('DOMContentLoaded', function() {
    setTimeout(() => {
        document.getElementById('simContent').style.opacity = '1';
    }, 50);
    renderQuestion(0);
    startTimer();
    buildDots();
});

// ============================================================
// ТАЙМЕР
// ============================================================
function startTimer() {
    timerInterval = setInterval(() => {
        secondsLeft--;
        updateTimerDisplay();
        if (secondsLeft <= 0) {
            clearInterval(timerInterval);
            finishExam();
        }
    }, 1000);
}

function updateTimerDisplay() {
    const m = Math.floor(secondsLeft / 60);
    const s = secondsLeft % 60;
    const display = `${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`;
    const el = document.getElementById('timerDisplay');
    el.textContent = display;
    // Червен таймер при < 5 минути
    if (secondsLeft <= 300) {
        el.className = 'text-[14px] font-black text-red-400 font-mono animate-pulse';
    }
}

// ============================================================
// РЕНДЕРИРАНЕ НА ВЪПРОС
// ============================================================
function preloadImage(idx) {
    if (idx >= 0 && idx < questions.length && questions[idx].image) {
        const img = new Image();
        img.src = questions[idx].image;
    }
}

const isFreePlanJs = window.SIMULATOR_DATA.isFreePlanJs;

// Free plan: after every 10th ANSWER an upgrade card takes the place of the question (js/upgrade-ad.js). It has no button of its own: the user goes on
// with the normal Back / Continue / dots, which show a question again.
// The card is not a question: it changes nothing in the counter or the dots, and a changed answer does not bring it back.
const AD_EVERY_ANSWERS = 10;

function adDueAfterAnswer(answeredBefore, answeredNow) {
    return isFreePlanJs && answeredNow > answeredBefore && answeredNow % AD_EVERY_ANSWERS === 0;
}

function adVisible() { return document.getElementById('adInterstitial').style.display === 'block'; }

async function showAdInterstitial(idx) {
    const adCard = document.getElementById('adInterstitial');
    document.getElementById('qBox').style.display = 'none';
    await fillUpgradeAd(document.getElementById('adInterstitialBody'), window.SIMULATOR_DATA.upgradePlans, window.SIMULATOR_DATA.upgradeUrl);
    if (currentIdx === idx) adCard.style.display = 'block';      // the user did not move to another question meanwhile
}

function renderQuestion(idx, keepScroll) {
    // keepScroll=true: re-render of the SAME question (answer picked, theme changed) - the page must
    // stay exactly where it is (on phones the chosen answer used to jump out of view).
    const prevScroll = keepScroll ? (document.getElementById('simMain') || {}).scrollTop : 0;
    currentIdx = idx;

    // Затваряме евентуален отворен lightbox от предишния въпрос - иначе
    // модалът оставаше отворен при преминаване напред/назад и изглеждаше
    // сякаш снимката на новия въпрос се отваря "сама" (потребителят
    // трябва изрично да кликне снимката, за да я увеличи всеки път).
    if (!keepScroll) closeImgModal();

    // Ресетваме скрола на 0 при всяка нова карта (въпрос ИЛИ реклама) - иначе
    // ако предишният въпрос е бил дълъг и потребителят е скролнал надолу,
    // следващата карта (включително рекламата) се появява на различно
    // разстояние от хедъра всеки път, вместо на едно и също фиксирано място.
    const mainEl = document.getElementById('simMain');
    if (mainEl && !keepScroll) mainEl.scrollTop = 0;

    document.getElementById('adInterstitial').style.display = 'none';
    document.getElementById('qBox').style.display = '';
    const q = questions[idx];

    // Главното число показва РЕАЛНИЯ номер на въпроса от банката с
    // въпроси на теста (q.id), не поредната позиция в текущата сесия -
    // важно за Mix/Simulator, където въпросите се подават разбъркано.
    document.getElementById('qNumber').textContent = isBgSim() ? `#${q.id}` : `#${q.id}.`;
    document.getElementById('qText').textContent = shownText(q.question);
    document.getElementById('qText').lang = textLang(q.question);
    // Брояч в хедъра (questionCounter): колко въпроса са ОТГОВОРЕНИ от колко (както "Answered" в Test/Mix/Mistakes),
    // не на кой по ред въпрос си в момента. END EXAM не се променя.
    // BG phones: once every question is answered the counter becomes the green Finish button (css/simulator-bg.css, js/simulator-menu.js)
    const counterReady = isBgSim() && Object.keys(answers).length >= totalQuestions;
    document.getElementById('questionCounter').textContent = `${Object.keys(answers).length} / ${totalQuestions}` + (counterReady ? ' ✓' : '');
    const counterBox = document.querySelector('.sim-hdr-counter');
    counterBox.classList.toggle('is-ready', counterReady);
    if (counterReady) { counterBox.setAttribute('role', 'button'); counterBox.setAttribute('tabindex', '0'); }
    else { counterBox.removeAttribute('role'); counterBox.removeAttribute('tabindex'); }

    // Progress бар
    const pct = ((idx) / totalQuestions) * 100;
    document.getElementById('progressBar').style.width = pct + '%';

    // Снимка (ако има)
    const imgWrap = document.getElementById('qImageWrap');
    if (q.image) {
        document.getElementById('qImage').src = q.image;
        imgWrap.classList.remove('hidden');
    } else {
        imgWrap.classList.add('hidden');
    }
    // Preload next and previous question images
    preloadImage(idx + 1);
    preloadImage(idx - 1);

    // Отговори
    const container = document.getElementById('answersContainer');
    container.innerHTML = '';
    const selectedOIdx = answers[q.id];
    container.classList.toggle('has-opt-images', q.options.some(o => o && o.image));   // css/option-image.css: two by two on wide screens

    q.options.forEach((opt, oIdx) => {
        const isSelected = selectedOIdx === oIdx;
        const btn = document.createElement('button');
        // На тъмен фон (#0B132B) дори "деликатен" полупрозрачен пастел
        // изглежда неестествено ярко/странно (силен контраст near-black
        // vs light lavender overlay). Затова: редa е ОЩЕ по-блед
        // (0.16 -> 0.08 opacity), а буквата е ПЛЪТЕН приглушен цвят
        // (не прозрачност) - чете се ясно като бадж, без да е неонов.
        // Интензитетът на реда (0-10, слайдер 'Answer Highlight Intensity')
        // мапва към opacity диапазон 0.02-0.30 - потребителят може сам да
        // регулира яркостта, вместо фиксирана стойност.
        const hi = window._highlightIntensity !== undefined ? window._highlightIntensity : 5;
        const rowOpacity = (0.02 + (hi / 10) * 0.28).toFixed(3);
        // На Light/White бледият виолет почти не се вижда на светъл фон,
        // а бял текст върху него е нечетим - за тези 2 теми ползваме
        // топъл кехлибарен акцент (съвпада с топлата им палитра) и
        // ТЪМЕН текст вместо бял.
        const theme = (document.getElementById('simContent') || {}).dataset ? document.getElementById('simContent').dataset.theme : DEFAULT_PREFS.theme;
        const isLightish = theme === 'light' || theme === 'white' || theme === 'ink';
        const selectedBg = theme === 'white' ? `rgba(37,99,235,${rowOpacity})` : isLightish ? `rgba(180,83,9,${rowOpacity})` : `rgba(167,139,250,${rowOpacity})`;
        const selectedTextColor = isLightish ? (theme === 'white' ? '#0a0a0a' : theme === 'ink' ? '#4a3c28' : '#3d2c1a') : '#ffffff';
        btn.className = `w-full flex items-center gap-4 rounded-xl p-4 text-[15px] font-medium transition text-left
            ${isSelected ? 'font-bold' : 'bg-[#1C2541]/40 text-slate-300'}`;
        if (isSelected) {
            btn.style.setProperty('background', selectedBg, 'important');
            btn.style.setProperty('color', selectedTextColor, 'important');
        }
        btn.onclick = () => selectAnswer(q.id, oIdx);
        btn.innerHTML = `
            <span class="flex items-center justify-center opt-letter font-bold shrink-0" style="width:32px">
                ${opt.letter.toUpperCase()}
            </span>
            ${optionBodyHtml(shownText(opt.text), opt)}
        `;
        btn.lastElementChild.lang = textLang(opt.text);
        container.appendChild(btn);
    });

    // Бутони
    // on the first question Back is hidden only when every question is answered (otherwise it walks back round to the last unanswered one)
    document.getElementById('btnBack').style.visibility = (idx === 0 && everyQuestionAnswered()) ? 'hidden' : 'visible';

    // Continue/Back остават ВИНАГИ видими - дори на последния въпрос,
    // клиентът може да иска да се върне назад и да прегледа отговорите си.
    // END EXAM се показва ДОПЪЛНИТЕЛНО на последния въпрос, не вместо
    // Continue бутона (nextQuestion() вече е безобиден no-op на последния
    // въпрос - currentIdx < totalQuestions-1 проверката просто не прави нищо).
    document.getElementById('btnNext').style.display = 'flex';
    
    // END EXAM бутонът е ВИНАГИ видим (на постоянното си място), но стилът
    // му се сменя динамично: блед (като заключения Mistakes бутон в
    // картата), докато НЕ всички въпроси са отговорени; зелен/активен,
    // само щом ВСИЧКИ въпроси са отговорени - НЕ просто
    // защото потребителят е стигнал до последния въпрос (предишно
    // поведение, поправено - бутонът светваше подвеждащо на #45, дори с
    // неотговорени по-рано въпроси).
    const finishBtn = document.getElementById('finishExamBtn');
    const answerableTotal = totalQuestions;
    const allAnswered = Object.keys(answers).length >= answerableTotal;
    if (allAnswered) {
        // Пастелен/мек зелен, не плътен bg-emerald-500 (беше твърде ярко,
        // "вадеше очите" по думите на потребителя) - същия принцип като
        // деликатните border/background стойности навсякъде другаде в
        // приложението (0.15-0.25 opacity range).
        finishBtn.className = 'font-black py-3 px-10 rounded-xl text-[13px] uppercase tracking-wider transition shadow-md cursor-pointer is-ready';
        finishBtn.style.cssText = 'background:rgba(52,211,153,0.22);color:#34d399;border:1px solid rgba(52,211,153,0.4)';
    } else {
        finishBtn.className = 'font-black py-3 px-10 rounded-xl text-[13px] uppercase tracking-wider transition cursor-not-allowed';
        finishBtn.style.cssText = 'background:rgba(16,185,129,0.05);color:rgba(52,211,153,0.3);border:1px solid rgba(16,185,129,0.1)';
    }

    // after "Go back to the test": the Finish button sits between the arrows and replaces the bottom End Exam button
    const navRowEl = document.getElementById('navRow');
    if (navRowEl) navRowEl.classList.toggle('has-finish', reviewMode);
    const reviewFinish = document.getElementById('btnFinishReview');
    if (reviewFinish) reviewFinish.style.display = reviewMode ? 'flex' : 'none';
    const finishWrapEl = document.getElementById('finishWrap');
    // the End Exam button shows only when every question is answered (until then the test just goes on)
    if (finishWrapEl) finishWrapEl.style.display = (reviewMode || !allAnswered) ? 'none' : 'block';

    updateDots();
    if (keepScroll && mainEl) mainEl.scrollTop = prevScroll;
}

// ============================================================
// ИЗБОР НА OFГОВОР
// ============================================================
// Language of a question / answer text, for the browser's hyphenation (css/simulator-bg.css, phones): Cyrillic = Bulgarian, otherwise English.
// BG texts come from the server with soft hyphens (services/hyphenation.py) so long words break at the end of a line. They are kept only in the
// phone layout; the classic layouts and the review show the plain text.
function shownText(text) {
    return isPhoneBg() || typeof text !== 'string' ? text : text.replace(/\u00ad/g, '');
}
function plainText(text) {
    return typeof text === 'string' ? text.replace(/\u00ad/g, '') : text;
}
function textLang(text) {
    return /[\u0400-\u04FF]/.test(text || '') ? 'bg' : 'en';
}

function selectAnswer(qId, oIdx) {
    if (isDemo && !demoAllowsAnswer(qId)) return;          // demo-limit.js: лимит на демото
    const answeredBefore = Object.keys(answers).length;
    answers[qId] = oIdx;
    renderQuestion(currentIdx, true);
    updateDots();
    const lastOne = answeredBefore < totalQuestions && everyQuestionAnswered();       // this answer completed the test
    if (isDemo) demoAfterAnswer();
    else if (!lastOne && adDueAfterAnswer(answeredBefore, Object.keys(answers).length)) showAdInterstitial(currentIdx);
    if (lastOne && !examFinished) openFinishPrompt();                                  // the popup comes before any ad
}

// ============================================================
// ВСИЧКИ ВЪПРОСИ СА ОТГОВОРЕНИ: попъп Finish / Go back to the test
// ============================================================
// Finish -> finishExam() (result is calculated and the result popup is shown). Go back -> the test stays open for checking the answers and a
// Finish button shows between the arrows (#btnFinishReview); it ends the test directly.
let reviewMode = false;

function openFinishPrompt() {
    const modal = document.getElementById('finishConfirmModal');
    if (modal) modal.style.display = 'block';
}
function closeFinishConfirm() {
    const modal = document.getElementById('finishConfirmModal');
    if (modal) modal.style.display = 'none';
}
function confirmFinish() {
    closeFinishConfirm();
    finishExam();
}
function backToReview() {
    closeFinishConfirm();
    reviewMode = true;
    renderQuestion(currentIdx, true);
}
document.addEventListener('keydown', function (e) {
    const modal = document.getElementById('finishConfirmModal');
    if (e.key === 'Escape' && modal && modal.style.display === 'block') backToReview();
});

// ============================================================
// НАВИГАЦИЯ
// ============================================================
// While some questions are still unanswered the arrows only walk through THOSE questions (next / previous unanswered, wrapping round the ends);
// when every question is answered they move one by one, so the answers can be checked.
function unansweredIdx(from, step) {
    for (let k = 1; k < totalQuestions; k++) {
        const i = ((from + step * k) % totalQuestions + totalQuestions) % totalQuestions;
        if (answers[questions[i].id] === undefined) return i;
    }
    return -1;
}
function everyQuestionAnswered() { return Object.keys(answers).length >= totalQuestions; }

function nextQuestion() {
    let i = -1;
    if (everyQuestionAnswered()) { if (currentIdx < totalQuestions - 1) i = currentIdx + 1; }
    else i = unansweredIdx(currentIdx, 1);
    if (i !== -1) renderQuestion(i);
    else if (adVisible()) renderQuestion(currentIdx, true);          // nowhere to go: the card closes, the question is back
}
function prevQuestion() {
    if (adVisible()) { renderQuestion(currentIdx, true); return; }   // Back from the card: the question that was just answered
    let i = -1;
    if (everyQuestionAnswered()) { if (currentIdx > 0) i = currentIdx - 1; }
    else i = unansweredIdx(currentIdx, -1);
    if (i !== -1) renderQuestion(i);
}

// ============================================================
// ТОЧКИ ИНДИКАТОРИ
// ============================================================
function buildDots() {
    const container = document.getElementById('dotIndicators');
    container.innerHTML = '';
    questions.forEach((q, idx) => {
        const dot = document.createElement('button');
        dot.id = `dot_${idx}`;
        dot.className = 'w-2 h-2 rounded-full bg-slate-700 transition';
        dot.onclick = () => renderQuestion(idx);
        container.appendChild(dot);
    });
}

function updateDots() {
    questions.forEach((q, idx) => {
        const dot = document.getElementById(`dot_${idx}`);
        if (!dot) return;
        if (idx === currentIdx) {
            dot.className = 'w-2.5 h-2.5 rounded-full dot-current transition';
        } else if (answers[q.id] !== undefined) {
            dot.className = 'w-2 h-2 rounded-full bg-emerald-400 transition';
        } else {
            dot.className = 'w-2 h-2 rounded-full bg-slate-700 transition';
        }
    });
}

// ============================================================
// ЗАВЪРШВАНЕ
// ============================================================
async function finishExam() {
    if (examFinished) return;
    if (isDemo) { demoFinish(); return; }                  // демото не праща нищо към сървъра: оценка и преглед са на платения абонамент

    const answerableTotal = totalQuestions;
    const unanswered = answerableTotal - Object.keys(answers).length;
    if (unanswered > 0) {
        // Намери първия неотговорен въпрос и навигирай директно до него -
        // симулаторът показва по 1 въпрос наведнъж (не скролваща страница
        // като обикновения тест), затова тук "отиване до въпроса" означава
        // renderQuestion(idx), не scrollIntoView.
        let firstUnansweredIdx = -1;
        for (let i = 0; i < questions.length; i++) {
            if (answers[questions[i].id] === undefined) {
                firstUnansweredIdx = i;
                break;
            }
        }
        if (firstUnansweredIdx !== -1) {
            renderQuestion(firstUnansweredIdx);
            const box = document.getElementById('qBox');
            if (box) {
                box.style.transition = 'box-shadow 0.3s ease';
                box.style.boxShadow = '0 0 0 1px rgba(232,160,32,0.25)';
                setTimeout(() => { box.style.boxShadow = 'none'; }, 2000);
            }
        }
        return;
    }

    examFinished = true;
    clearInterval(timerInterval);

    try {
        // Конвертирай answers към string ключове
        const answersPayload = {};
        Object.entries(answers).forEach(([k, v]) => { answersPayload[String(k)] = v; });

        // ID-тата на въпросите на теста.
        const questionIds = questions.map(q => q.id);

        const duration = EXAM_SECONDS - secondsLeft;

        const submitUrl = `/test/${testId}/submit`;
        const res = await fetch(submitUrl, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                answers: answersPayload, 
                test_type: 'simulator',
                question_ids: questionIds,
                duration: duration
            })
        });
        if (!res.ok) {
            let errText = '';
            try { errText = await res.text(); } catch (_) {}
            throw new Error(`HTTP ${res.status}: ${errText.slice(0, 300)}`);
        }
        const data = await res.json();

        if (data.error) {
            examFinished = false;
            alert(data.message || t('An error occurred while submitting the test. Please try again.'));
            return;
        }

        const answered = Object.keys(answers).length;
        const wrong = answered - data.score;
        const skipped = answerableTotal - answered;
        const timeUsed = (EXAM_SECONDS - secondsLeft);
        const mUsed = Math.floor(timeUsed / 60);
        const sUsed = timeUsed % 60;

        // Изпитът се смята за положен само при >=90% верни (или <=10% грешни) -
        // взимаме РЕШЕНИЕТО директно от сървъра (data.passed), който вече
        // изчислява това коректно в submit_test(). ПОПРАВКА НА БЪГ: преди
        // тук имаше отделна клиентска формула ("wrong < 6"), която грешно
        // показваше "ПОЛОЖЕН!" дори при 50% грешни отговори (напр. 3 грешни
        // от 10 = 70% -> показваше PASSED вместо FAILED).
        const examPassed = data.passed;

        const icon = document.getElementById('resultIcon');
        const title = document.getElementById('resultTitle');
        if (examPassed) {
            icon.className = 'w-16 h-16 rounded-2xl flex items-center justify-center text-3xl mx-auto bg-emerald-500/20 border border-emerald-500/30';
            icon.innerHTML = '<i class="fa-solid fa-trophy text-emerald-400"></i>';
            title.textContent = t('PASSED');
            title.className = 'text-xl font-black text-emerald-400';
        } else {
            icon.className = 'w-16 h-16 rounded-2xl flex items-center justify-center text-3xl mx-auto bg-red-500/20 border border-red-500/30';
            icon.innerHTML = '<i class="fa-solid fa-anchor text-red-400"></i>';
            title.textContent = t('FAILED');
            title.className = 'text-xl font-black text-red-400';
        }

        document.getElementById('resultScore').innerHTML =
            `<span class="${examPassed ? 'text-emerald-400' : 'text-red-400'}">${data.percent}%</span>`;

        document.getElementById('resultStats').innerHTML = `
            <p>${t('Answered:')} <b class="text-white">${answered}</b> ${t('of')} <b class="text-white">${answerableTotal}</b></p>
            <p>
                <span class="text-emerald-400 font-bold">✓ ${t('Correct:')} ${data.score}</span> &nbsp;|&nbsp;
                <span class="text-red-400 font-bold">✗ ${t('Wrong:')} ${wrong}</span> &nbsp;|&nbsp;
                <span class="text-slate-500">${t('Skipped:')} ${skipped}</span>
            </p>
            <p class="text-slate-500">${t('Time:')} ${String(mUsed).padStart(2,'0')}:${String(sUsed).padStart(2,'0')} ${t('minutes')}</p>
            <p class="text-[10px] text-slate-600 mt-1">${t('Minimum 90% to pass')}</p>
        `;

        document.getElementById('resultModal').classList.remove('hidden');
        // Свързваме 'Review' бутона с реалния /result/<id> запис —
        // СЪЩИЯ pattern като test.js (viewMistakesBtn), result_id се
        // връща от сървъра след успешен submit.
        const simViewBtn = document.getElementById('simViewResultBtn');
        if (simViewBtn && data.result_id) {
            simViewBtn.href = `/result/${data.result_id}`;
        }
    } catch(e) {
        examFinished = false;
        alert(t('Error submitting the test:') + ' ' + (e && e.message ? e.message : e) + '\n\n' + t('Please copy this message and send it for diagnostics.'));
    }
}

function reviewAnswers() {
    document.getElementById('resultModal').classList.add('hidden');
    // Скрий симулатор view, покажи пълен преглед
    document.getElementById('simContent').style.display = 'none';
    document.getElementById('fullReview').style.display = 'block';

    const container = document.getElementById('fullReviewContainer');
    container.innerHTML = '';

    questions.forEach((q, idx) => {
        const selectedOIdx = answers[q.id];
        const isAnswered = selectedOIdx !== undefined;
        const isCorrect = isAnswered && q.options[selectedOIdx].isCorrect;

        const box = document.createElement('div');
        box.className = `qbox_review bg-[#0B132B] border rounded-xl p-4 space-y-2 ${!isAnswered ? 'border-slate-700/20' : isCorrect ? 'border-slate-700/30' : 'border-red-500/20'}`;

        const imgHtml = q.image ? `
            <div class="mt-2 mb-2">
                <img src="${q.image}" class="q-image"
                     onclick="toggleLightbox(this.src, this)">
            </div>` : '';

        let html = `
            <div class="flex items-start justify-between gap-2">
                <p class="text-[13px] font-bold text-white leading-relaxed flex-1">
                    <span class="mr-1">#${q.id}.</span>
                    ${plainText(q.question)}
                </p>
                ${!isAnswered
                    ? '<span class="bg-slate-700/50 text-slate-400 border border-slate-600/30 px-1.5 py-0.5 rounded text-[8px] font-bold uppercase shrink-0">' + t('Skipped') + '</span>'
                    : ''
                }
            </div>
            <div class="space-y-1">
        `;

        q.options.forEach((opt, oIdx) => {
            const isSel = isAnswered && selectedOIdx === oIdx;
            const isCorr = opt.isCorrect;
            // БЪГ ФИКС (anti-duplication): преди тук нямаше НИКАКЪВ bg-* клас -
            // само text цвят + почти невидим 12% opacity border, докато test.js
            // (Test/Mix/Mistakes review) отдавна използва solid bg-emerald-500/20
            // / bg-rose-500/20 - двете дублирани имплементации се разминаха,
            // Simulator Full Review изглеждаше "измит", без реална цветова
            // разлика верен/грешен отговор. Сега СЪЩИТЕ Tailwind класове,
            // is-correct/is-wrong/is-neutral marker класовете се пазят (ползват
            // се от goToNextMistake() навигацията по-долу).
            let cls = 'opt-label flex items-center gap-2 px-3 py-2 rounded-lg text-[12px] transition ';
            let bgStyle = '';
            if (isCorr) {
                cls += 'is-correct text-slate-200 font-bold';
                bgStyle = 'background:rgba(16,185,129,var(--hi-opacity,0.16))';
            } else if (isSel) {
                cls += 'is-wrong text-slate-200';
                bgStyle = 'background:rgba(244,63,94,var(--hi-opacity,0.16))';
            } else {
                cls += 'is-neutral text-slate-500';
                bgStyle = 'background:rgba(11,19,43,0.4)';
            }

            html += `<div class="${cls}" style="${bgStyle}">
                <span class="font-black text-[10px] w-5 shrink-0">${opt.letter.toUpperCase()})</span>
                ${optionBodyHtml(plainText(opt.text), opt, 'opt-text')}
                ${isCorr ? '<i class="fa-solid fa-check text-[9px] ml-auto text-emerald-400"></i>' : ''}
                ${isSel && !isCorr ? '<i class="fa-solid fa-xmark text-[9px] ml-auto text-red-400"></i>' : ''}
            </div>`;
        });

        html += '</div>';
        box.innerHTML = imgHtml + html;
        container.appendChild(box);
    });

    // Индекс за "Go to first mistake" (frMistakeBtn) - следваща грешка при
    // повторно натискане, циклично връща се на 1-вата след последната.
    window._reviewMistakeCursor = -1;
}

// Скролва до СЛЕДВАЩАТА грешка в review списъка (цикличо - след
// последната грешка се връща на 1-вата). Търси .qbox_review елементи,
// съдържащи поне един .is-wrong ред (грешно избран отговор).
// Image viewer (toggleLightbox/closeImgModal/drag): js/image-lightbox.js

// Клавиши A/(←) = Back, D/(→) = Continue - само докато решаваш теста
// (не докато пишеш в поле за текст, ако някога има такова на страницата).
document.addEventListener('keydown', function(e) {
    const tag = (e.target && e.target.tagName) || '';
    if (tag === 'INPUT' || tag === 'TEXTAREA') return;
    if (examFinished) return;
    // e.code = физическата позиция на клавиша (KeyA/KeyD/ArrowLeft/ArrowRight),
    // независимо от активната клавиатурна подредба (латиница/кирилица).
    // e.key връща различен символ на кирилица ('а' кирилица != 'a' латиница),
    // затова НЕ го ползваме тук - иначе бутоните не работят при БГ подредба.
    if (e.code === 'KeyA' || e.code === 'ArrowLeft') {
        e.preventDefault();
        prevQuestion();
    } else if (e.code === 'KeyD' || e.code === 'ArrowRight') {
        e.preventDefault();
        nextQuestion();
    }
});
