"""The "Load" mode menu (demo + library): translated with t(), and always placed inside the visible screen by the shared dropdown-place.js."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEMO = (ROOT / 'app/static/js/demo.js').read_text(encoding='utf-8')
LIB = (ROOT / 'app/static/js/library.js').read_text(encoding='utf-8')
PLACE = (ROOT / 'app/static/js/dropdown-place.js').read_text(encoding='utf-8')


def test_demo_menu_texts_go_through_t():
    for key in ('Load', 'Test', 'Mix', 'Mistakes', 'Simulator', 'All questions in order', 'Questions shuffled', 'Not available in the demo'):
        assert "${t('%s')}" % key in DEMO, key
    assert 'tSimLabel(tst.simulator_label)' in DEMO and 'tSimLabel(simLabel)' in LIB


def test_js_dictionary_has_the_menu_texts():
    from app.services.i18n_bg_js import BG_JS
    for key in ('Load', 'Choose Mode', 'Test', 'Mix', 'Mistakes', 'Simulator', 'All questions in order', 'Questions shuffled',
                'Not available in the demo', 'questions', 'minutes'):
        assert key in BG_JS, key


def test_both_menus_use_the_shared_placement_and_close_on_scroll():
    assert 'placeDropdown(dd, btn)' in DEMO and 'placeDropdown(dd, btn)' in LIB
    assert 'resetDropdown(' in DEMO and 'resetDropdown(' in LIB
    assert "addEventListener('scroll'" in DEMO and "addEventListener('scroll'" in LIB
    for needle in ('clientWidth', 'innerHeight', 'maxHeight', 'overflowY', 'position = \'fixed\''):
        assert needle in PLACE, needle


def test_pages_load_the_shared_script(client):
    html = client.get('/demo').get_data(as_text=True)
    assert 'js/dropdown-place.js' in html


def test_demo_menu_has_no_heading_and_gold_icons():
    assert 'Choose Mode' not in DEMO and 'demo-ddm' in DEMO
    for icon in ('fa-graduation-cap', 'fa-shuffle', 'fa-circle-xmark', 'fa-flag-checkered'):
        assert icon in DEMO, icon
    css = (ROOT / 'app/static/css/mode-menu.css').read_text(encoding='utf-8')
    assert '.demo-ddm{' in css and '.dmi{' in css and '#e8a020' in css
