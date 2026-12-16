"""
tests/integration/test_news_opened_first.py
===========================================
Отворената новина е на най-горното място в колоната с новините (всички екрани), а останалите са под нея в досегашния си ред:
плочките на таблото (dashboard.js, pinDashNews) и лентата в News Center на телефон (news_center.js, pinNewsFirst).
Браузърният тест (телефон 390px и компютър 1280px) е пуснат ръчно с Playwright.
"""
import json
import shutil
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[2] / 'app' / 'static' / 'js'
NC = (JS / 'news_center.js').read_text(encoding='utf-8')
DASH = (JS / 'dashboard.js').read_text(encoding='utf-8')
READER = (JS / 'dash_news_reader.js').read_text(encoding='utf-8')


def test_opening_a_post_pins_it_first_everywhere():
    assert 'function pinNewsFirst(posts, id)' in NC
    assert 'window._newsFirstId = scrollToId' in NC and 'pinNewsFirst(await res.json(), window._newsFirstId)' in NC
    assert 'window._newsFirstId = id;' in NC                       # отворена в News Center -> при връщане е първа
    assert 'window.pinDashNews = id =>' in DASH and 'pinNewsFirst(applyBaseOrder(posts), firstId)' in DASH
    assert READER.count('pinDashNews(id)') == 2                   # openDashNews + openDashNewsPost


def test_pin_helper_moves_only_the_opened_post():
    if not shutil.which('node'):
        return
    start = NC.index('function pinNewsFirst')
    fn = NC[start:NC.index('function ncEscape')]
    script = fn + """
const p = [1,2,3,4].map(id => ({id}));
const ids = a => a.map(x => x.id);
console.log(JSON.stringify([ids(pinNewsFirst(p,3)), ids(pinNewsFirst(p,1)), ids(pinNewsFirst(p,9)), ids(pinNewsFirst(p,null)), ids(pinNewsFirst(p,4))]));
"""
    out = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [[3, 1, 2, 4], [1, 2, 3, 4], [1, 2, 3, 4], [1, 2, 3, 4], [4, 1, 2, 3]]
