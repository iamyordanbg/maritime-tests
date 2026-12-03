"""Демо лимитът в браузъра (demo-limit.js), пуснат в node с подменени глобални обекти: последният позволен отговор отвежда към началната
страница (където излиза прозорецът, js/demo-limit-popup.js), нов въпрос след лимита се блокира, смяна на вече даден отговор е позволена,
демото не праща заявки."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[2] / 'app' / 'static' / 'js' / 'demo-limit.js'
pytestmark = pytest.mark.skipif(shutil.which('node') is None, reason='node не е наличен')

HARNESS = """
const popups = []; const redirects = []; let fetched = 0, cleared = 0;
global.fetch = () => { fetched++; throw new Error('demo must not call the server'); };
global.window = { %s: { demoLimit: %d }, location: { replace: u => redirects.push(u) } };
global.document = {
  getElementById: id => redirects.length && id === 'demoLimitPopup' ? popups[redirects.length - 1] : null,
  createElement: () => ({ style: {}, addEventListener() {}, remove() { popups.pop(); } }),
  body: { appendChild: el => popups.push(el) },
};
global.clearInterval = () => { cleared++; };
global.isDemo = true; global.answers = {}; global.timerInterval = 1;
%s
function pick(qId) { if (!demoAllowsAnswer(qId)) return false; answers[qId] = 1; demoAfterAnswer(); return true; }
%s
"""


def _run(limit, body, data='SIMULATOR_DATA'):
    script = HARNESS % (data, limit, JS.read_text(encoding='utf-8'), body)
    out = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_last_allowed_answer_redirects_to_the_landing_page_and_blocks_new_questions():
    out = _run(10, """
const res = []; for (let q = 1; q <= 9; q++) pick(q);
res.push(redirects.length);                 // след 9 отговора няма пренасочване
pick(10); res.push(redirects.length); res.push(redirects[0]);   // последният позволен отговор отвежда към началната страница
res.push(pick(11)); res.push(answers[11] === undefined);        // нов въпрос над лимита: блокиран
res.push(pick(3));                       // вече даден отговор може да се смени
console.log(JSON.stringify(res));""")
    assert out == [0, 1, '/?demo-limit=10', False, True, True]


def test_finish_in_the_demo_goes_to_the_landing_page_and_never_calls_the_server():
    out = _run(10, "demoFinish(); console.log(JSON.stringify([redirects.length, fetched, cleared]));")
    assert out == [1, 0, 1]


def test_limit_comes_from_the_page_data_not_from_a_constant():
    out = _run(2, "const r=[]; pick(1); r.push(redirects.length); pick(2); r.push(redirects.length); console.log(JSON.stringify(r));")
    assert out == [0, 1]


def test_test_and_mix_pages_use_the_same_limit_from_test_data():
    """Test и Mix (test.js) ползват същия лимит — от TEST_DATA, не от SIMULATOR_DATA."""
    out = _run(10, "const r=[]; for (let q=1;q<=9;q++) pick(q); r.push(redirects.length); pick(10); r.push(redirects.length); console.log(JSON.stringify(r));",
               data='TEST_DATA')
    assert out == [0, 1]
