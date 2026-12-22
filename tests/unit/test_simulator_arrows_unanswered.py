"""Simulator arrows: while questions are unanswered they walk only through those; when all are answered they move one by one."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = (Path(__file__).resolve().parents[2] / 'app/static/js/simulator.js').read_text(encoding='utf-8')
pytestmark = pytest.mark.skipif(shutil.which('node') is None, reason='node is not available')


def _fn(name):
    m = re.search(r'^(?:async )?function %s\(.*?^}\n' % name, JS, re.S | re.M)
    return m.group(0)


def _run(total, answered, cur, calls):
    src = '\n'.join(_fn(n) for n in ('unansweredIdx', 'everyQuestionAnswered', 'nextQuestion', 'prevQuestion'))
    script = f"""
const totalQuestions = {total}; const questions = Array.from({{length: {total}}}, (_, i) => ({{id: i + 1}}));
const answers = {{}}; {json.dumps(answered)}.forEach(i => answers[i + 1] = 'a');
let currentIdx = {cur}; const adVisible = () => false; const rendered = [];
function renderQuestion(i) {{ currentIdx = i; rendered.push(i); }}
{src}
for (const c of {json.dumps(calls)}) (c === 'n' ? nextQuestion : prevQuestion)();
console.log(JSON.stringify(rendered));"""
    return json.loads(subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout)


def test_next_goes_to_the_next_unanswered_question():
    assert _run(6, [0, 1, 3], 1, ['n']) == [2]
    assert _run(6, [0, 1, 3], 2, ['n', 'n']) == [4, 5]


def test_next_wraps_round_to_the_first_unanswered_question():
    assert _run(6, [0, 1, 3], 5, ['n']) == [2]


def test_back_goes_to_the_previous_unanswered_question_and_wraps():
    assert _run(6, [0, 1, 3], 4, ['p']) == [2]
    assert _run(6, [2, 3, 4], 0, ['p']) == [5]


def test_only_one_unanswered_question_left_arrows_stay_put():
    assert _run(4, [0, 1, 3], 2, ['n', 'p']) == []


def test_everything_answered_arrows_move_one_by_one():
    assert _run(4, [0, 1, 2, 3], 0, ['n', 'n', 'p']) == [1, 2, 1]
    assert _run(4, [0, 1, 2, 3], 3, ['n']) == []
    assert _run(4, [0, 1, 2, 3], 0, ['p']) == []


def test_back_button_is_hidden_on_the_first_question_only_when_all_answered():
    assert "(idx === 0 && everyQuestionAnswered()) ? 'hidden' : 'visible'" in JS
