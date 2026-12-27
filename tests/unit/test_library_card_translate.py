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


def test_open_always_opens_the_menu_even_when_the_free_simulator_is_used():
    """The limit note comes from the Simulator row of the menu (buildLibDD), not from the Open button."""
    start = JS.index('function renderCard(t)')
    body = JS[start:JS.index('\nfunction renderRanks', start)]
    assert 'simLimitReachedForCard' not in body and 'libToggleDD(this)' in body
    dd = JS[JS.index('function buildLibDD'):JS.index('// Title on ONE line')]
    assert 'Daily Limit Reached' in dd and 'simulator_available_today' in dd
