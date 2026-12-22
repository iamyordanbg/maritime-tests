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


# ---- all questions answered: popup (Finish / Go back to the test), then a Finish button between the arrows ----
HTML = (Path(__file__).resolve().parents[2] / 'app/templates/user/simulator.html').read_text(encoding='utf-8')
CSS_BG = (Path(__file__).resolve().parents[2] / 'app/static/css/simulator-bg.css').read_text(encoding='utf-8')
BG = (Path(__file__).resolve().parents[2] / 'app/services/i18n_bg.py').read_text(encoding='utf-8')


def test_popup_is_in_every_layout_uses_the_shared_design_and_the_interface_language():
    assert "{% if test.administration == 'BG' %}\n<!-- All questions" not in HTML           # not BG-only any more
    pop = HTML.split('id="finishConfirmModal"')[1].split('<!-- FULL REVIEW')[0]
    assert 'auth-panel narrow center' in pop and 'dn-icon' in pop
    for key in ('You have answered all the questions.', 'Finish the test to see your result, or go back and check your answers.',
                'Finish test', 'Go back to the test'):
        assert "{{ _('%s') }}" % key in pop, key
    for key in ('You have answered all the questions.', 'Finish the test to see your result, or go back and check your answers.', 'Go back to the test', 'Finish test'):
        assert "'%s':" % key in BG, key
    assert '[["confirmFinish"]]' in pop and '[["backToReview"]]' in pop


def test_third_button_sits_in_the_nav_row_between_the_arrows_and_ends_the_test():
    row = HTML.split('id="navRow"')[1].split('id="finishWrap"')[0]
    assert row.index('id="btnBack"') < row.index('id="btnFinishReview"') < row.index('id="btnNext"')
    assert '[["finishExam"]]' in row.split('id="btnFinishReview"')[0][-120:] and 'display:none' in row.split('id="btnFinishReview"')[1][:80]
    assert '#btnFinishReview { order: 2;' in CSS_BG


def _flow(calls_js, total=3, answered=(0, 1)):
    src = '\n'.join(_fn(n) for n in ('unansweredIdx', 'everyQuestionAnswered', 'selectAnswer', 'openFinishPrompt', 'closeFinishConfirm',
                                    'confirmFinish', 'backToReview'))
    script = f"""
const totalQuestions = {total}; const questions = Array.from({{length: {total}}}, (_, i) => ({{id: i + 1}}));
const answers = {{}}; {json.dumps(list(answered))}.forEach(i => answers[i + 1] = 0);
let currentIdx = 2, examFinished = false, isDemo = false, isFreePlanJs = false, reviewMode = false; const log = [];
const modal = {{style: {{display: 'none'}}}};
global.document = {{getElementById: id => id === 'finishConfirmModal' ? modal : null, addEventListener() {{}}}};
function renderQuestion(i) {{ currentIdx = i; log.push('render' + i + (reviewMode ? ':review' : '')); }}
function updateDots() {{}} function demoAfterAnswer() {{}} function demoAllowsAnswer() {{ return true; }}
function adDueAfterAnswer() {{ return true; }} function showAdInterstitial() {{ log.push('AD'); }}
function finishExam() {{ log.push('FINISH'); }}
{src}
{calls_js}
console.log(JSON.stringify({{log, modal: modal.style.display, reviewMode}}));"""
    return json.loads(subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout)


def test_popup_opens_only_when_the_last_answer_completes_the_test_and_before_any_ad():
    r = _flow("selectAnswer(3, 1);")
    assert r['modal'] == 'block' and 'AD' not in r['log']
    r = _flow("selectAnswer(3, 1); closeFinishConfirm(); selectAnswer(3, 0);")             # changing an answer later: no new popup
    assert r['modal'] == 'none'
    assert _flow("selectAnswer(2, 1);", answered=(0,))['modal'] == 'none'                  # still unanswered questions: no popup


def test_finish_in_the_popup_ends_the_test_and_go_back_opens_review_mode():
    r = _flow("selectAnswer(3, 1); confirmFinish();")
    assert 'FINISH' in r['log'] and r['modal'] == 'none'
    r = _flow("selectAnswer(3, 1); backToReview();")
    assert 'FINISH' not in r['log'] and r['modal'] == 'none' and r['reviewMode'] is True and r['log'][-1].endswith(':review')
