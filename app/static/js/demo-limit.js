// app/static/js/demo-limit.js
// Публичното демо (Try free demo: Test, Mix, Simulator) — общ лимит: свободно разглеждане и избор на отговори, но НЕ повече от
// demoLimit отговора — след последния излиза прозорец с предложение за абонамент. Демото не праща нищо към сървъра и не записва
// нищо: оценката и прегледът са функции на платения абонамент. Верните отговори не идват в страницата (виж app/services/demo.py).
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

// След избрания отговор: щом е достигнат лимитът (последният позволен отговор), излиза прозорецът.
function demoAfterAnswer() {
    if (demoAnsweredCount() >= demoLimit()) showDemoLimitPopup();
}

// „Finish“ и краят на времето: в демото няма оценка — предлага се абонамент.
function demoFinish() {
    if (typeof timerInterval !== 'undefined') clearInterval(timerInterval);      // само симулаторът има таймер
    showDemoLimitPopup();
}

function closeDemoLimitPopup() {
    const el = document.getElementById('demoLimitPopup');
    if (el) el.remove();
}

function showDemoLimitPopup() {
    if (document.getElementById('demoLimitPopup')) return;
    const overlay = document.createElement('div');
    overlay.id = 'demoLimitPopup';
    overlay.style.cssText = 'position:fixed;inset:0;z-index:99999;background:rgba(0,0,0,0.6);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;padding:16px;overflow-y:auto';
    overlay.innerHTML = `
        <div style="background:#fff;border-radius:20px;padding:32px;max-width:380px;width:100%;box-shadow:0 30px 80px rgba(0,0,0,0.4);position:relative;box-sizing:border-box">
            <button type="button" data-on-click='[["closeDemoLimitPopup"]]' style="position:absolute;top:14px;right:14px;background:none;border:none;color:#94a3b8;font-size:20px;cursor:pointer;line-height:1;padding:4px;min-width:36px;min-height:36px">✕</button>
            <p style="color:#0B132B;font-size:16px;font-weight:800;margin:0 0 10px">Demo limit reached</p>
            <p style="color:#64748b;font-size:13px;line-height:1.6;margin:0 0 20px">You have answered ${demoLimit()} questions in the demo. To continue with the study plan, choose a suitable subscription. It unlocks all tests, your results and the review of every answer.</p>
            <a href="/register" style="background:#6c5ce7;color:#fff;border:none;border-radius:10px;padding:13px 24px;font-size:14px;font-weight:700;text-decoration:none;display:block;text-align:center;letter-spacing:0.05em;min-height:36px;box-sizing:border-box">
                CHOOSE SUBSCRIPTION
            </a>
            <div style="text-align:center;margin-top:12px">
                <button type="button" data-on-click='[["closeDemoLimitPopup"]]' style="background:none;border:none;color:#94a3b8;font-size:12px;cursor:pointer;text-decoration:underline;min-height:36px">Close</button>
            </div>
        </div>`;
    document.body.appendChild(overlay);
    overlay.addEventListener('click', function(e) {
        if (e.target === overlay) overlay.remove();
    });
}
