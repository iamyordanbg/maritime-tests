// app/static/js/demo-limit.js
// Публичното демо (Try free demo: Test, Mix, Simulator) — общ лимит: свободно разглеждане и избор на отговори, но НЕ повече от
// demoLimit отговора — след последния страницата отвежда към началната (landing), където излиза прозорецът с предложение за абонамент
// (js/demo-limit-popup.js). Демото не праща нищо към сървъра и не записва
// нищо: оценката и прегледът са функции на платения абонамент. Верните отговори не идват в страницата (виж app/services/demo.py);
// с настройката „Верен отговор: веднага след избор“ се иска само този на отговорения въпрос.
// Ползва глобалния answers (от simulator.js или test.js, зареден преди този файл); лимитът е в SIMULATOR_DATA / TEST_DATA.

function demoLimit() {
    return (window.SIMULATOR_DATA || window.TEST_DATA).demoLimit;
}

function demoAnsweredCount() {
    return Object.keys(answers).length;
}

// Нов въпрос над лимита не се отговаря; вече отговорен въпрос може да си смени отговора.
function demoAllowsAnswer(qId) {
    if (answers[qId] !== undefined || demoAnsweredCount() < demoLimit()) return true;
    showDemoLimitPopup();
    return false;
}

// След избрания отговор: щом е достигнат лимитът (последният позволен отговор), се отива към началната страница с прозореца.
// Когато верният отговор се показва веднага, последният се вижда за малко, преди страницата да се смени.
const DEMO_LAST_ANSWER_MS = 2500;
function demoAfterAnswer() {
    if (demoAnsweredCount() < demoLimit()) return;
    if (typeof revealOn === 'function' && revealOn()) setTimeout(showDemoLimitPopup, DEMO_LAST_ANSWER_MS);
    else showDemoLimitPopup();
}

function demoKnowsCorrect(qId) {
    return optionsMap[qId].some(o => o.isCorrect);
}

// Иска верния отговор на въпрос, който вече е отговорен; true = вече е известен.
async function demoLoadCorrect(qId) {
    const res = await fetch(`/demo/test/${testId}/answer`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question_id: qId }),
    }).catch(() => null);
    if (!res || !res.ok) return false;
    const { correct } = await res.json();
    optionsMap[qId].forEach((o, i) => { o.isCorrect = i === correct; });
    return true;
}

// „Finish“ и краят на времето: в демото няма оценка — предлага се абонамент (на началната страница).
function demoFinish() {
    if (typeof timerInterval !== 'undefined') clearInterval(timerInterval);      // само симулаторът има таймер
    showDemoLimitPopup();
}

// Демото свършва: на заден план се отваря началната страница, а прозорецът излиза върху нея (параметърът demo-limit носи лимита).
function showDemoLimitPopup() {
    window.location.replace('/?demo-limit=' + encodeURIComponent(demoLimit()));
}
