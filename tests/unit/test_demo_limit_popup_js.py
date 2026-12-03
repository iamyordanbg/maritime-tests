"""The end-of-demo popup of the landing page (demo-limit-popup.js): opens only with ?demo-limit=<count>, cleans the address and shows the count."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[2] / 'app' / 'static' / 'js' / 'demo-limit-popup.js'
pytestmark = pytest.mark.skipif(shutil.which('node') is None, reason='node is not available')


def _run(search):
    script = """
let replaced = null, focused = false;
const els = { demoLimitModal: { style: {} }, demoLimitCount: { textContent: '' }, demoLimitRegister: { focus() { focused = true; } } };
global.window = { location: { search: %s, pathname: '/', hash: '' } };
global.history = { replaceState: (a, b, url) => { replaced = url; } };
global.document = { getElementById: id => els[id] || null, addEventListener() {} };
%s
console.log(JSON.stringify({ display: els.demoLimitModal.style.display || null, count: els.demoLimitCount.textContent, replaced, focused }));
""" % (json.dumps(search), JS.read_text(encoding='utf-8'))
    return json.loads(subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout)


def test_popup_opens_with_the_limit_and_cleans_the_address():
    out = _run('?demo-limit=10')
    assert out['display'] == 'block' and out['count'] == 10 and out['replaced'] == '/' and out['focused']


@pytest.mark.parametrize('search', ['', '?x=1', '?demo-limit=abc', '?demo-limit=0', '?demo-limit=-3'])
def test_no_popup_without_a_valid_limit(search):
    out = _run(search)
    assert out['display'] is None and out['replaced'] is None
