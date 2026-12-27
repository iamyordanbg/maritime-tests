"""Try free demo (landing): всеки тест се отваря с Test / Mix / Simulator, Mistakes е блед и показва известие (demo.js, test.js)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[2] / 'app' / 'static' / 'js'
pytestmark = pytest.mark.skipif(shutil.which('node') is None, reason='node не е наличен')


def _card(test):
    script = f"""
global.window = {{ DEMO_DATA: {{ tests: [] }}, addEventListener() {{}} }};
global.document = {{ getElementById: () => null, addEventListener() {{}}, querySelectorAll: () => [] }};
{(JS / 'i18n.js').read_text(encoding='utf-8')}
{(JS / 'library-tonnage.js').read_text(encoding='utf-8')}
{(JS / 'demo.js').read_text(encoding='utf-8')}
console.log(JSON.stringify(renderTestCard({json.dumps(test)})));"""
    return json.loads(subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.parametrize('is_demo', [True, False])
def test_every_test_gets_the_same_menu_whether_or_not_it_is_a_demo_test(is_demo):
    html = _card({'id': 7, 'title': 'T', 'question_count': 50, 'simulator_label': '40 q', 'is_demo': is_demo})
    for mode in ('test', 'mix', 'simulator'):
        assert f'/demo/test/7?mode={mode}' in html
    assert 'DEMO' not in html and 'Subscription required' not in html and html.count('fa-lock') == 1     # only Mistakes


def test_mistakes_entry_is_faded_and_only_shows_a_notice():
    html = _card({'id': 7, 'title': 'T', 'question_count': 5, 'simulator_label': 'x'})
    assert 'dml--off' in html and 'showDemoMistakesNotice' in html and 'mode=mistakes' not in html


def test_test_js_hooks_the_demo_limit_and_never_submits_in_the_demo():
    js = (JS / 'test.js').read_text(encoding='utf-8')
    assert 'isDemo && !demoAllowsAnswer(qId)' in js and 'demoAfterAnswer()' in js
    body = js.split('async function submitTest()')[1]
    # Check работи както в платения Test: при неотговорени въпроси само води до първия такъв (без прозорец), демо прозорецът е чак след това
    assert body.index('firstUnansweredIdx') < body.index('if (isDemo) { demoFinish(); return; }') < body.index("fetch(submitUrl")


def test_reading_settings_do_not_call_the_server_in_the_demo():
    js = (JS / 'reading-prefs.js').read_text(encoding='utf-8')
    for fn in ('async function setPref', 'async function resetPrefsToDefault', 'async function loadPrefs'):
        body = js.split(fn)[1].split('\n}\n')[0]
        assert 'prefsDemoOnly()' in body and body.index('prefsDemoOnly()') < body.index("fetch('/api/test-preferences'")
