"""The public demo (10 answers, then a sign-up popup on the landing page) is only for visitors without an account.
A signed-in user (Free / Basic / Plus / Gold / promo code) never gets it: access is by plan only, and the old "demo test" flag opens nothing."""
import json
from pathlib import Path

import pytest

AJAX = {'X-Requested-With': 'XMLHttpRequest'}
ROOT = Path(__file__).resolve().parents[2]
QS = json.dumps([{'id': i, 'question': f'Q{i}', 'options': [{'text': 'a', 'isCorrect': True}, {'text': 'b', 'isCorrect': False}]} for i in range(1, 4)])


@pytest.fixture
def free_logged(client, free_user):
    client.post('/login', data={'email': 'free@test.bg', 'password': 'Test123'}, headers=AJAX)
    return free_user


@pytest.fixture
def basic_logged(client, basic_user):
    client.post('/login', data={'email': 'basic@test.bg', 'password': 'Test123'}, headers=AJAX)
    return basic_user


def test_signed_in_user_is_redirected_away_from_the_demo(client, db, regular_test, free_logged):
    tid = regular_test.id
    for mode, target in (('simulator', f'/test/{tid}/simulator'), ('test', f'/test/{tid}'), ('mix', f'/test/{tid}?shuffle=true')):
        res = client.get(f'/demo/test/{tid}?mode={mode}')
        assert res.status_code == 302 and res.headers['Location'].endswith(target), mode
    assert client.get(f'/demo/test/{tid}').headers['Location'].endswith(f'/test/{tid}/simulator')      # no mode = the demo default (simulator)


def test_visitor_still_gets_the_demo_with_the_limit(client, db, regular_test):
    regular_test.questions_json = QS
    db.session.commit()
    html = client.get(f'/demo/test/{regular_test.id}?mode=test').get_data(as_text=True)
    assert 'isDemo: true' in html and 'demoLimit: 10' in html and 'js/demo-limit.js' in html


def test_regular_pages_of_a_signed_in_user_carry_no_demo_limit(client, db, regular_test, basic_logged, basic_user):
    from app.models.plan_grant import PlanGrant
    tid = PlanGrant.query.filter_by(user_id=basic_user.id).first().library_test_id
    for path in (f'/test/{tid}', f'/test/{tid}/simulator'):
        res = client.get(path)
        assert res.status_code == 200, path
        html = res.get_data(as_text=True)
        assert 'isDemo: false' in html and 'js/demo-limit.js' not in html and 'demoLimit: null' in html, path


def test_demo_flag_opens_nothing_for_a_free_user(client, db, demo_test, free_logged):
    demo_test.questions_json = QS
    db.session.commit()
    assert client.get(f'/test/{demo_test.id}').headers['Location'].endswith('/library')
    assert client.get(f'/test/{demo_test.id}/simulator').headers['Location'].endswith('/library')


def test_library_has_no_demo_cards_or_links_and_shows_the_free_plan_days(client, free_logged):
    from app.services.plans import FREE_PLAN
    html = client.get('/library').get_data(as_text=True)
    assert f"for {FREE_PLAN['days']} days." in html and '1 week' not in html
    js = (ROOT / 'app/static/js/library.js').read_text(encoding='utf-8')
    assert 'is_demo' not in js and '/demo/test' not in js and 'lib-badge--demo' not in js
    assert '1 week' not in js


def test_demo_limit_popup_uses_the_shared_popup_design_and_is_landing_only(client):
    html = client.get('/').get_data(as_text=True)
    box = html.split('id="demoLimitModal"')[1].split('<!-- Contact popup')[0]
    assert 'auth-overlay' in html.split('id="demoLimitModal"')[1][:60] and 'auth-panel narrow center' in box and 'dn-icon' not in box
    assert 'openRegisterModal' in box and '/register' not in box
    js = (ROOT / 'app/static/js/demo-limit-popup.js').read_text(encoding='utf-8')
    assert 'cssText' not in js and 'innerHTML' not in js and 'createElement' not in js


def test_the_correct_answer_in_the_demo_is_remembered_and_not_stopped_by_a_shared_address(client, db, regular_test):
    from pathlib import Path
    from app.services import demo
    js = Path(__file__).resolve().parents[2] / 'app/static/js'
    prefs = (js / 'reading-prefs.js').read_text(encoding='utf-8')
    assert "sessionStorage.setItem(DEMO_REVEAL_KEY" in prefs and prefs.count('demoPrefs()') == 3          # defined, used when loaded and when reset
    assert 'setTimeout(showDemoLimitPopup, DEMO_LAST_ANSWER_MS)' in (js / 'demo-limit.js').read_text(encoding='utf-8')
    regular_test.questions_json = json.dumps([{'id': 1, 'question': 'Q', 'options': [{'text': 'a', 'isCorrect': True}, {'text': 'b', 'isCorrect': False}]}])
    db.session.commit()

    def ask(ip):
        return client.post(f'/demo/test/{regular_test.id}/answer', json={'question_id': 1}, headers={'X-Forwarded-For': ip}).status_code
    demo._shown.clear()
    assert {ask('93.123.0.5') for _ in range(demo.SHOWN_MAX)} == {200} and ask('93.123.0.5') == 429          # one visitor
    assert {ask('167.82.173.48') for _ in range(demo.SHOWN_MAX + 5)} == {200}                                 # a server of the hosting: many visitors
    demo._shown.clear()
