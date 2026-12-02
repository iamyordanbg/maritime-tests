"""Демо лимитът в браузъра (simulator-demo.js), пуснат в node с подменени глобални обекти: 15-ият отговор отваря прозореца,
нов въпрос след лимита се блокира, смяна на вече даден отговор е позволена, демото не праща заявки."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[2] / 'app' / 'static' / 'js' / 'simulator-demo.js'
pytestmark = pytest.mark.skipif(shutil.which('node') is None, reason='node не е наличен')

HARNESS = """
const popups = []; let fetched = 0, cleared = 0;
global.fetch = () => { fetched++; throw new Error('demo must not call the server'); };
global.window = { SIMULATOR_DATA: { demoLimit: %d } };
global.document = {
  getElementById: id => popups.length && id === 'demoLimitPopup' ? popups[popups.length - 1] : null,
  createElement: () => ({ style: {}, addEventListener() {}, remove() { popups.pop(); } }),
  body: { appendChild: el => popups.push(el) },
};
global.clearInterval = () => { cleared++; };
global.isDemo = true; global.answers = {}; global.timerInterval = 1;
%s
function pick(qId) { if (!demoAllowsAnswer(qId)) return false; answers[qId] = 1; demoAfterAnswer(); return true; }
%s
"""


def _run(limit, body):
    script = HARNESS % (limit, JS.read_text(encoding='utf-8'), body)
    out = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_popup_opens_at_the_last_allowed_answer_and_blocks_new_questions():
    out = _run(15, """
const res = []; for (let q = 1; q <= 14; q++) pick(q);
res.push(popups.length);                 // след 14 отговора няма прозорец
pick(15); res.push(popups.length);       // 15-ият отговор отваря прозореца
closeDemoLimitPopup(); res.push(popups.length);
res.push(pick(16)); res.push(popups.length); res.push(answers[16] === undefined);   // нов въпрос над лимита: блокиран, прозорецът пак излиза
closeDemoLimitPopup();
res.push(pick(3));                       // вече даден отговор може да се смени
console.log(JSON.stringify(res));""")
    assert out == [0, 1, 0, False, 1, True, True]


def test_finish_in_the_demo_shows_the_popup_and_never_calls_the_server():
    out = _run(15, "demoFinish(); console.log(JSON.stringify([popups.length, fetched, cleared]));")
    assert out == [1, 0, 1]


def test_limit_comes_from_the_page_data_not_from_a_constant():
    out = _run(2, "const r=[]; pick(1); r.push(popups.length); pick(2); r.push(popups.length); console.log(JSON.stringify(r));")
    assert out == [0, 1]
