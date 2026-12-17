"""Very large tests can be solved in parts: /test/<id>?part=2&of=3 loads only part 2 of 3, the part is saved on the result and shown
after the test name in History; Mistakes keep using the answers of every part; the dashboard card shows "Custom" only for a large
test with an active plan. (services/test_parts.py)"""
import json
from datetime import datetime, timedelta
from pathlib import Path
import pytest
from werkzeug.security import generate_password_hash
from app.models.test import Test
from app.models.user import User
from app.models.plan_grant import PlanGrant
from app.models.result import TestResult

ROOT = Path(__file__).resolve().parents[2] / 'app'


def _questions(n):
    return [{'id': i + 1, 'question': f'Question {i + 1}', 'options': [{'letter': 'a', 'text': 'x', 'isCorrect': True}, {'letter': 'b', 'text': 'y', 'isCorrect': False}]}
            for i in range(n)]


@pytest.fixture
def big(db):
    t = Test(title='Parts big test', category='deck', level='Operational Level', questions_json=json.dumps(_questions(400)), question_count=400, administration='BG')
    s = Test(title='Parts small test', category='deck', level='Operational Level', questions_json=json.dumps(_questions(20)), question_count=20, administration='BG')
    db.session.add_all([t, s])
    db.session.commit()
    yield t, s
    TestResult.query.filter(TestResult.test_id.in_([t.id, s.id])).delete(synchronize_session=False)
    PlanGrant.query.filter(PlanGrant.library_test_id.in_([t.id, s.id])).delete(synchronize_session=False)
    for x in (t, s):
        db.session.delete(x)
    db.session.commit()


@pytest.fixture
def user(db, big):
    u = User(name='Parts', email='parts@test.bg', password=generate_password_hash('Test123'), plan='plus', is_active=True, is_admin=False, email_verified=True)
    db.session.add(u)
    db.session.commit()
    db.session.add(PlanGrant(user_id=u.id, plan='plus', quota=100, tests_used=0, library_test_id=big[0].id,
                             activated_at=datetime.utcnow(), expires_at=datetime.utcnow() + timedelta(days=10)))
    db.session.commit()
    yield u
    TestResult.query.filter_by(user_id=u.id).delete()
    PlanGrant.query.filter_by(user_id=u.id).delete()
    db.session.delete(u)
    db.session.commit()


def _login(client, user):
    with client.session_transaction() as s:
        s['user_id'] = user.id
        s['user_name'] = user.name


def _loaded_ids(html):
    marker = 'allQuestions: '
    start = html.index(marker) + len(marker)
    return [q['id'] for q in json.JSONDecoder().raw_decode(html[start:])[0]]


def test_a_part_loads_only_its_questions(client, user, big):
    _login(client, user)
    t = big[0]
    assert _loaded_ids(client.get(f'/test/{t.id}').get_data(as_text=True)) == list(range(1, 401))
    for part, of in ((1, 5), (3, 5), (5, 5), (2, 4), (6, 6)):
        ids = _loaded_ids(client.get(f'/test/{t.id}?part={part}&of={of}').get_data(as_text=True))
        size = -(-400 // of)
        assert ids == list(range((part - 1) * size + 1, min(part * size, 400) + 1))


def test_mix_shuffles_inside_the_part(client, user, big):
    _login(client, user)
    ids = _loaded_ids(client.get(f'/test/{big[0].id}?part=2&of=5&shuffle=true').get_data(as_text=True))
    assert sorted(ids) == list(range(81, 161)) and ids != sorted(ids)


def test_a_bad_part_or_a_small_test_loads_the_whole_test(client, user, big):
    _login(client, user)
    for bad in ('part=0&of=5', 'part=6&of=5', 'part=2&of=7', 'part=2&of=1', 'part=2', 'of=3', 'part=x&of=y', ''):
        assert len(_loaded_ids(client.get(f'/test/{big[0].id}?{bad}').get_data(as_text=True))) == 400, bad
    admin_like = client.get(f'/test/{big[1].id}?part=2')
    # the small test is outside the user's plan, so it just redirects; nothing is cut
    assert admin_like.status_code in (200, 302)


def test_the_simulator_ignores_a_part(client, user, big):
    _login(client, user)
    html = client.get(f'/test/{big[0].id}/simulator?part=4&of=5').get_data(as_text=True)
    marker = 'questions: '
    qs = json.JSONDecoder().raw_decode(html[html.index(marker) + len(marker):])[0]
    assert qs and any(q['id'] <= 240 or q['id'] > 320 for q in qs)        # drawn from the whole test, not from part 4
    assert 'partOf' not in html


def _submit(client, test, part, of=5, test_type='test'):
    answers = {str(i): 0 for i in range(1, 6)}
    return client.post(f'/test/{test.id}/submit', json={'answers': answers, 'question_ids': list(range(1, 6)), 'test_type': test_type, 'duration': 10, 'part': part, 'part_of': of})


def test_the_solved_part_is_saved_and_shown_in_the_history(client, user, big):
    _login(client, user)
    assert _submit(client, big[0], 2, 3).status_code == 200
    r = TestResult.query.filter_by(user_id=user.id).one()
    assert (r.part, r.part_of, r.part_label) == (2, 3, '2/3')
    assert 'Parts big test · 2/3' in client.get('/history').get_data(as_text=True)
    items = client.get('/api/history?offset=0&limit=5').get_json()['items']
    assert items[0]['title'].endswith('· 2/3')


def test_no_part_when_not_chosen_or_not_allowed(client, user, big):
    _login(client, user)
    _submit(client, big[0], None, None)
    _submit(client, big[0], 9, 5, test_type='mix')              # out of range
    _submit(client, big[0], 3, 5, test_type='mistakes')         # Mistakes always cover the whole test
    _submit(client, big[0], 3, 5, test_type='simulator')        # so does the Simulator
    assert [(r.part, r.part_of) for r in TestResult.query.filter_by(user_id=user.id).order_by(TestResult.id)] == [(None, None)] * 4


def test_dashboard_shows_custom_only_for_a_large_test(client, user, big, db):
    _login(client, user)
    html = client.get('/dashboard').get_data(as_text=True)
    assert html.count('class="dash-parts"') == 1 and 'data-splits="2,3,4,5,6"' in html and 'dash-parts-custom' in html
    assert 'data-part-link' in html and 'js/test-parts.js' in html
    PlanGrant.query.filter_by(user_id=user.id).update({'library_test_id': big[1].id})
    db.session.commit()
    assert 'dash-parts' not in client.get('/dashboard').get_data(as_text=True)


def test_js_and_css_exist_and_mistakes_link_has_no_part():
    js = (ROOT / 'static/js/test-parts.js').read_text()
    for fn in ('partsCustom', 'pickSplit', 'toggleParts', 'pickPart'):
        assert f'window.{fn}' in js
    assert "'&of='" in js
    tpl = (ROOT / 'templates/user/_dash_testcard.html').read_text()
    assert tpl.count('data-part-link') == 2          # Test and Mix only - not Sim, not Mistakes
    assert 'dash-parts-tip' in tpl and 'Parts apply to Test and Mix only.' in tpl
    css = (ROOT / 'static/css/dashboard.css').read_text() + (ROOT / 'static/css/dashboard-mobile.css').read_text()
    assert '.dash-parts-ctl' in css and '.dash-part-btn' in css and '.dash-parts-custom' in css
    assert 'showTip' in js and '.dash-parts-tip' in css and 'hover: hover' in css and 'data-stage="custom"]:hover' in css
    assert 'has-pick' in js and '.dash-parts-row.has-pick' in css       # a chosen part stays clear, the others stay faint
