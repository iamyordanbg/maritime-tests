"""Прозорецът за края на демото на началната страница (demo-limit-popup.js): излиза само при ?demo-limit=<брой>, чисти адреса и показва броя."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[2] / 'app' / 'static' / 'js' / 'demo-limit-popup.js'
pytestmark = pytest.mark.skipif(shutil.which('node') is None, reason='node не е наличен')


def _run(search):
    script = """
const popups = []; let replaced = null;
global.window = { location: { search: %s, pathname: '/', hash: '' } };
global.history = { replaceState: (a, b, url) => { replaced = url; } };
global.document = {
  getElementById: id => id === 'demoLimitPopup' && popups.length ? popups[popups.length - 1] : null,
  createElement: () => ({ style: {}, addEventListener() {}, remove() { popups.pop(); } }),
  body: { appendChild: el => popups.push(el) },
};
%s
console.log(JSON.stringify({ n: popups.length, replaced, html: popups[0] ? popups[0].innerHTML : '' }));
""" % (json.dumps(search), JS.read_text(encoding='utf-8'))
    return json.loads(subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout)


def test_popup_opens_with_the_limit_and_cleans_the_address():
    out = _run('?demo-limit=10')
    assert out['n'] == 1 and out['replaced'] == '/'
    assert 'answered 10 questions' in out['html'] and '/register' in out['html']


@pytest.mark.parametrize('search', ['', '?x=1', '?demo-limit=abc', '?demo-limit=0', '?demo-limit=-3'])
def test_no_popup_without_a_valid_limit(search):
    out = _run(search)
    assert out['n'] == 0 and out['replaced'] is None
