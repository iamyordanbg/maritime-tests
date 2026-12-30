"""Solving-page settings (Test / Mix / Mistakes / All Mistakes, not the simulator): how the questions are shown (strip / one at a time)
and whether the correct answer is shown right after the choice. Saved per account with the other reading settings."""
import pathlib
import re

from app.models.user import User
from app.services.reading_defaults import DEFAULT_TEST_LAYOUT, DEFAULT_REVEAL_ANSWERS, TEST_LAYOUTS

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _login(client, user):
    with client.session_transaction() as s:
        s['user_id'] = user.id


def test_defaults_are_the_old_behaviour_strip_and_answers_hidden_until_the_end(client, db, admin_user):
    _login(client, admin_user)
    prefs = client.get('/api/test-preferences').get_json()
    assert prefs['test_layout'] == DEFAULT_TEST_LAYOUT == 'list'
    assert prefs['reveal_answers'] is DEFAULT_REVEAL_ANSWERS is False


def test_choices_are_saved_in_the_account_and_reset_returns_the_defaults(client, db, admin_user):
    _login(client, admin_user)
    client.post('/api/test-preferences', json={'test_layout': 'single', 'reveal_answers': True})
    prefs = client.get('/api/test-preferences').get_json()
    assert prefs['test_layout'] == 'single' and prefs['reveal_answers'] is True
    client.post('/api/test-preferences', json={'test_layout': 'nonsense'})
    assert client.get('/api/test-preferences').get_json()['test_layout'] == 'single'         # an unknown value is ignored
    client.post('/api/test-preferences', json={'reset': True})
    prefs = client.get('/api/test-preferences').get_json()
    assert prefs['test_layout'] == 'list' and prefs['reveal_answers'] is False


def test_browser_defaults_match_the_server_defaults():
    js = (ROOT / 'app/static/js/reading-prefs.js').read_text(encoding='utf-8')
    block = re.search(r'const DEFAULT_PREFS = \{(.*?)\};', js).group(1)
    assert f"test_layout:'{DEFAULT_TEST_LAYOUT}'" in block and 'reveal_answers:false' in block and "mistakes_order:'order'" in block
    assert set(TEST_LAYOUTS) == {'list', 'single'}


def test_only_the_solving_page_offers_the_two_settings_and_the_panel_has_collapsible_sections(client, db, admin_user, demo_test):
    html = client.get(f'/demo/test/{demo_test.id}?mode=test').get_data(as_text=True)
    assert 'data-pref-btn="test_layout"' in html and 'data-pref-btn="reveal_answers"' in html
    assert 'data-pref-btn="mistakes_order"' not in html          # only All Mistakes -> Load
    assert html.count('<details class="prefs-acc"') == 4 and 'id="singleNav"' in html and 'css/test-single.css' in html
    sim = client.get(f'/demo/test/{demo_test.id}?mode=simulator').get_data(as_text=True)
    assert 'data-pref-btn="test_layout"' not in sim and 'data-pref-btn="reveal_answers"' not in sim
    assert sim.count('<details class="prefs-acc"') == 2


def test_single_mode_css_shows_only_the_active_question_and_js_has_no_inline_handlers():
    css = (ROOT / 'app/static/css/test-single.css').read_text(encoding='utf-8')
    assert '[id^="qbox_"]:not(.q-active)' in css and 'display: none !important' in css
    js = (ROOT / 'app/static/js/test.js').read_text(encoding='utf-8')
    for name in ('function revealQuestion', 'function showSingle', 'function applyLayout', 'function renderUpTo'):
        assert name in js
