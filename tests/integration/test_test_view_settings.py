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


def test_only_the_solving_page_offers_the_two_settings_and_the_menu_has_a_short_first_screen(client, db, admin_user, demo_test):
    html = client.get(f'/demo/test/{demo_test.id}?mode=test').get_data(as_text=True)
    assert 'data-pref-switch="test_layout"' in html and 'data-pref-switch="reveal_answers"' in html
    assert 'data-pref-switch="mistakes_order"' not in html          # only All Mistakes -> Load
    assert re.findall(r'data-screen="(\w+)"', html) == ['main', 'text', 'background'] and 'id="singleNav"' in html and 'css/test-single.css' in html
    sim = client.get(f'/demo/test/{demo_test.id}?mode=simulator').get_data(as_text=True)
    assert 'data-pref-switch' not in sim
    assert re.findall(r'data-screen="(\w+)"', sim) == ['main', 'text', 'background'] and 'href="/demo" class="pm-row pm-exit"' in sim


def test_single_mode_css_shows_only_the_active_question_and_js_has_no_inline_handlers():
    css = (ROOT / 'app/static/css/test-single.css').read_text(encoding='utf-8')
    assert '[id^="qbox_"]:not(.q-active)' in css and 'display: none !important' in css
    js = (ROOT / 'app/static/js/test.js').read_text(encoding='utf-8')
    for name in ('function revealQuestion', 'function showSingle', 'function applyLayout', 'function renderUpTo'):
        assert name in js


def test_the_note_about_the_statistics_is_only_where_a_run_counts(client, db, admin_user, demo_test):
    assert 'data-pref-note' not in client.get(f'/demo/test/{demo_test.id}?mode=test').get_data(as_text=True)          # the demo keeps nothing
    _login(client, admin_user)
    html = client.get(f'/test/{demo_test.id}').get_data(as_text=True)
    assert 'data-pref-note="reveal_answers" hidden' in html and 'are not counted in your statistics' in html


def test_a_run_with_shown_answers_is_kept_but_not_counted_in_the_scale(client, db, admin_user, demo_test):
    from app.models.result import TestResult
    from app.services.readiness import scale_of
    _login(client, admin_user)
    TestResult.query.filter_by(user_id=admin_user.id).delete()
    db.session.commit()
    qs = demo_test.get_playable_questions()
    body = {'answers': {str(q['id']): 0 for q in qs}, 'question_ids': [q['id'] for q in qs], 'test_type': 'test', 'duration': 5}
    assert 'result_id' in client.post(f'/test/{demo_test.id}/submit', json={**body, 'revealed': True}).get_json()
    runs = lambda: TestResult.query.filter_by(user_id=admin_user.id).order_by(TestResult.id.desc()).all()
    assert len(runs()) == 1 and runs()[0].revealed is True and scale_of(runs()) is None
    client.post(f'/test/{demo_test.id}/submit', json={**body, 'test_type': 'mix'})
    assert len(runs()) == 2 and runs()[0].revealed is False and scale_of(runs()) == scale_of(runs()[:1]) and scale_of(runs())
    TestResult.query.filter_by(user_id=admin_user.id).delete()          # the fixtures delete the user and the test
    db.session.commit()


def test_a_chosen_answer_gets_only_one_colour():
    """With the correct answers shown at once the colour of a plain choice never comes first (also while the demo waits for the server)."""
    import pathlib
    js = (pathlib.Path(__file__).resolve().parents[2] / 'app/static/js/test.js').read_text(encoding='utf-8')
    assert js.count('if (revealOn()) revealQuestion(qId);\n    else highlightSelected(qId, answers[qId]);') == 1 and js.count('showChosen(') == 3
    assert js.count('highlightSelected(') == 3          # showChosen, unrevealQuestion and the function itself
    wait = js.split('if (isDemo && !demoKnowsCorrect(qId)) {')[1].split('return;')[0]
    assert 'lockQuestion(qId, true)' in wait and 'else unrevealQuestion(qId)' in wait


def test_a_setting_changes_the_page_in_one_picture():
    """No fading of the answers after the page, no other question on the screen, no scrollbar that comes and goes; the settings come with the page."""
    import pathlib
    app_dir = pathlib.Path(__file__).resolve().parents[2] / 'app'
    read = lambda f: (app_dir / f).read_text(encoding='utf-8')
    prefs, css, order, sim = read('static/js/reading-prefs.js'), read('static/css/reading-theme.css'), read('static/js/question-order.js'), read('static/js/simulator.js')
    assert "html.classList.add('prefs-applying')" in prefs and 'withoutFading(() => keepQuestionInPlace(() => drawPrefs(prefs)))' in prefs and 'window.READING_PREFS' in prefs
    assert 'html.prefs-applying' in css and 'scrollbar-gutter: stable' in css
    assert 'replaceQuestions(list, list.indexOf(shown), true)' in order
    assert 'renderQuestion' not in sim.split('window.onPrefsApplied = ')[1].split('};')[0]          # the question is not drawn again, only its colours
    for page in ('test', 'simulator', 'result_review', 'all_mistakes_review'):
        html = read(f'templates/user/{page}.html')
        assert "layouts/_steady_solve.html" in html and 'transition:opacity' not in html, page
