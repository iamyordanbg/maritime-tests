"""renderCard(t) в library.js: параметърът `t` е тестът и засенчва глобалната функция за превод t().
Затова вътре в renderCard преводът трябва да се вика като window.t(...), иначе на безплатен потребител
картите не се рисуват ("t is not a function")."""
import re
from pathlib import Path

JS = (Path(__file__).resolve().parents[2] / 'app' / 'static' / 'js' / 'library.js').read_text()


def test_render_card_never_calls_the_shadowed_t():
    start = JS.index('function renderCard(t)')
    end = JS.index('\nfunction renderRanks', start)
    body = JS[start:end]
    assert not re.search(r"(?<![.\w])t\('", body), 'inside renderCard use window.t(...), t is the test object'
    assert "window.t('Open')" in body
