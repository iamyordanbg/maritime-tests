"""Dashboard: an empty card for a paid plan / promo code without a test; Library: a test already active is offered
"load into the promo code" or "open in my plan" during a promo activation."""
import json
from datetime import datetime, timedelta

import pytest

from app.models.gold_grant import GoldGrant
from app.models.plan_grant import PlanGrant
from app.models.promo import PromoCode
from app.models.promo_grant import PromoGrant
from app.models.test import Test


@pytest.fixture(autouse=True)
def _cleanup(db):
    yield
    db.session.rollback()
    from app.models.result import TestResult
    for model in (TestResult, PromoGrant, GoldGrant, PlanGrant, PromoCode):
        model.query.delete()
    db.session.commit()


def _login(client, email):
    client.post('/login', data={'email': email, 'password': 'Test123'}, headers={'X-Requested-With': 'XMLHttpRequest'})


def _test(db):
    t = Test(title='T1', level='Operational Level', category='deck', is_demo=False,
             questions_json=json.dumps([{"id": 1, "question": "Q", "options": [{"text": "A", "isCorrect": True}]}]))
    db.session.add(t)
    db.session.commit()
    return t


def test_plan_without_a_test_shows_an_empty_card_and_the_library_fills_it(client, db, free_user):
    now = datetime.utcnow()
    free_user.plan, free_user.is_active = 'plus', True
    db.session.add(PlanGrant(user_id=free_user.id, plan='plus', quota=15, activated_at=now, expires_at=now + timedelta(days=9)))
    t = _test(db)
    db.session.commit()
    _login(client, free_user.email)
    html = client.get('/dashboard').get_data(as_text=True)
    assert 'dash-testcard--empty' in html and html.count('dash-testcard--empty') == 1
    assert 'No test selected yet' not in html
    assert client.post('/library/select', json={'test_id': t.id}).get_json()['success']
    html = client.get('/dashboard').get_data(as_text=True)
    assert 'dash-testcard--empty' not in html and 'T1' in html


def test_promo_grant_without_a_test_shows_an_empty_card_and_gets_the_picked_test(client, db, free_user):
    now = datetime.utcnow()
    free_user.plan, free_user.is_active = 'gold', True
    db.session.add(PromoCode(code='EMPTYPR1', is_custom=True, plan='gold', usage_limit_type='multiple',
                             expires_at=now + timedelta(days=5)))
    db.session.add(PromoGrant(user_id=free_user.id, test_ids='[]', quota=20, activated_at=now,
                              expires_at=now + timedelta(days=9), promo_code='EMPTYPR1'))
    t = _test(db)
    db.session.commit()
    _login(client, free_user.email)
    assert 'dash-testcard--empty' in client.get('/dashboard').get_data(as_text=True)
    r = client.post('/library/select', json={'test_id': t.id})
    assert r.get_json()['success']
    g = PromoGrant.query.filter_by(promo_code='EMPTYPR1').first()
    assert g.test_id_list() == [t.id] and g.department == 'deck'
    assert 'dash-testcard--empty' not in client.get('/dashboard').get_data(as_text=True)


def test_promo_with_a_department_restriction_refuses_the_other_department(client, db, free_user):
    now = datetime.utcnow()
    free_user.plan, free_user.is_active = 'gold', True
    db.session.add(PromoCode(code='RESTR001', is_custom=True, plan='gold', department_restriction='engine',
                             usage_limit_type='multiple', expires_at=now + timedelta(days=5)))
    db.session.add(PromoGrant(user_id=free_user.id, test_ids='[]', quota=20, activated_at=now,
                              expires_at=now + timedelta(days=9), promo_code='RESTR001'))
    t = _test(db)
    db.session.commit()
    _login(client, free_user.email)
    r = client.post('/library/select', json={'test_id': t.id})
    assert r.status_code == 400 and PromoGrant.query.first().test_id_list() == []


def test_library_has_the_active_test_popup_and_it_is_in_both_languages(client, db, free_user):
    _login(client, free_user.email)
    en = client.get('/library').get_data(as_text=True)
    assert 'id="activeTestModal"' in en and 'Open in my plan' in en and 'Load into the promo code' in en
    client.set_cookie('landing_lang', 'bg')
    bg = client.get('/library').get_data(as_text=True)
    assert 'Отвори в моя план' in bg and 'Зареди към промо кода' in bg and 'Open in my plan' not in bg


def test_entering_a_code_makes_the_grant_at_once_and_leaving_keeps_an_empty_card(client, db, free_user):
    """The user enters a valid code, is taken to the Library and goes straight to the dashboard: the code is on the dashboard as an empty
    card (with its ID and "Choose a test"), the code's usage is counted, and a later pick fills that same grant."""
    now = datetime.utcnow()
    promo = PromoCode(code='MT-ENTRY-001', is_custom=True, plan='gold', usage_limit_type='single', topics_allowed=1,
                      duration_days=30, tests_quota_override=40, expires_at=now + timedelta(days=5))
    t = _test(db)
    db.session.add(promo)
    db.session.commit()
    _login(client, free_user.email)

    assert client.get('/activate?code=MT-ENTRY-001').status_code == 302
    g = PromoGrant.query.filter_by(user_id=free_user.id, promo_code='MT-ENTRY-001').one()
    assert g.test_id_list() == [] and g.quota == 40
    db.session.expire_all()
    assert PromoCode.query.filter_by(code='MT-ENTRY-001').one().is_used is True        # a 1-person code is used from now on

    html = client.get('/dashboard').get_data(as_text=True)                              # the user leaves the Library
    assert 'dash-testcard--empty' in html and 'MT-ENTRY-001' in html

    # back in the Library (the flow is still in the session): the pick goes into the same grant, no second grant
    r = client.post('/library/select', json={'test_id': t.id})
    assert r.get_json()['success']
    assert PromoGrant.query.filter_by(user_id=free_user.id).count() == 1
    assert PromoGrant.query.filter_by(user_id=free_user.id).one().test_id_list() == [t.id]
    assert 'dash-testcard--empty' not in client.get('/dashboard').get_data(as_text=True)


def test_two_test_code_keeps_the_first_pick_when_the_page_is_closed(client, db, free_user):
    now = datetime.utcnow()
    db.session.add(PromoCode(code='MT-TWO-0001', is_custom=True, plan='gold', usage_limit_type='multiple', topics_allowed=2,
                             expires_at=now + timedelta(days=5)))
    t = _test(db)
    db.session.commit()
    _login(client, free_user.email)
    client.get('/activate?code=MT-TWO-0001')
    r = client.post('/library/select', json={'test_id': t.id})
    assert r.get_json().get('gold_prompt_second') is True
    assert PromoGrant.query.filter_by(user_id=free_user.id).one().test_id_list() == [t.id]     # saved, not only in the session


def test_active_plus_stops_the_code_at_the_entry_and_nothing_is_created(client, db, basic_user):
    now = datetime.utcnow()
    basic_user.plan_expires_at = now + timedelta(days=5)
    db.session.add(PromoCode(code='MT-PLUS-0001', is_custom=True, plan='gold', usage_limit_type='multiple',
                             expires_at=now + timedelta(days=5)))
    db.session.commit()
    _login(client, basic_user.email)
    r = client.get('/activate?code=MT-PLUS-0001')
    assert r.status_code == 200 and 'active Basic plan' in r.get_data(as_text=True)
    assert PromoGrant.query.count() == 0


def test_code_with_three_tests_keeps_an_empty_card_until_all_are_picked(client, db, free_user):
    now = datetime.utcnow()
    promo = PromoCode(code='THREEPICK', is_custom=True, plan='gold', usage_limit_type='multiple', topics_allowed=3, duration_days=5,
                      tests_quota_override=30, expires_at=now + timedelta(days=9))
    tests = []
    for i in range(3):
        t = Test(title=f'T{i}', level='Operational Level', category='deck', is_demo=False,
                 questions_json=json.dumps([{"id": 1, "question": "Q", "options": [{"text": "A", "isCorrect": True}]}]))
        tests.append(t)
    db.session.add(promo)
    db.session.add_all(tests)
    db.session.commit()
    _login(client, free_user.email)
    client.get('/activate?code=THREEPICK')
    # first pick starts the flow; the page is then closed (session flow dropped) - the rest must not be lost
    first = client.post('/library/select', json={'test_id': tests[0].id}).get_json()
    assert first['gold_prompt_second'] and first['picks_left'] == 2          # the popup counts the real tests left (3 allowed - 1 chosen)
    assert 'Tests left to choose: 2' in client.get('/library').get_data(as_text=True)      # and so does a reloaded Library
    with client.session_transaction() as s:
        s.pop('activate_flow', None); s.pop('gold_first_test_id', None); s.pop('gold_first_test_title', None)
    html = client.get('/dashboard').get_data(as_text=True)
    assert html.count('dash-testcard--empty') == 1 and 'Tests left to choose for this code: 2' in html and 'THREEPICK' in html
    # the Library gives the next picks to the same grant, a repeated test is refused
    assert client.post('/library/select', json={'test_id': tests[1].id}).get_json()['success']
    assert client.post('/library/select', json={'test_id': tests[1].id}).status_code == 400
    html = client.get('/dashboard').get_data(as_text=True)
    assert 'Tests left to choose for this code: 1' in html
    assert client.post('/library/select', json={'test_id': tests[2].id}).get_json()['success']
    grant = PromoGrant.query.filter_by(user_id=free_user.id, promo_code='THREEPICK').one()
    assert sorted(grant.test_id_list()) == sorted(t.id for t in tests)
    assert 'dash-testcard--empty' not in client.get('/dashboard').get_data(as_text=True)


def test_more_tests_popup_is_not_closed_by_pageshow_and_closes_itself_after_7_seconds():
    from pathlib import Path
    js = Path('app/static/js/library.js').read_text(encoding='utf-8')
    assert "addEventListener('pageshow', function(e) {" in js and 'if (!e.persisted) return;' in js
    assert 'GOLD_SECOND_AUTO_CLOSE_MS = 7000' in js and 'setTimeout(closeGoldSecondPrompt, GOLD_SECOND_AUTO_CLOSE_MS)' in js


def test_every_test_of_a_code_has_its_own_counter(client, db, free_user):
    """Two tests under one code: the code's quota limits each test separately (the card stays one, every row has its counter)."""
    from app.models.result import TestResult
    from app.utils.grants import test_access_lock
    now = datetime.utcnow()
    tests = []
    for i in range(2):
        t = Test(title=f'Own{i}', level='Operational Level', category='deck', is_demo=False,
                 questions_json=json.dumps([{"id": 1, "question": "Q", "options": [{"text": "A", "isCorrect": True}]}]))
        tests.append(t)
    db.session.add_all(tests)
    db.session.commit()
    a, b = tests
    free_user.plan, free_user.is_active = 'gold', True
    db.session.add(PromoGrant(user_id=free_user.id, department='deck', level='Operational Level', test_ids=json.dumps([a.id, b.id]),
                              quota=2, tests_used=0, activated_at=now - timedelta(hours=1), expires_at=now + timedelta(days=5), promo_code='OWNCNT1'))
    db.session.add(PromoCode(code='OWNCNT1', is_custom=True, plan='gold', usage_limit_type='multiple', topics_allowed=2, expires_at=now + timedelta(days=9)))
    for _ in range(2):          # test A is solved twice = its own counter is used up
        db.session.add(TestResult(user_id=free_user.id, test_id=a.id, score=0, total=1, percent=0, passed=False, answers_json='{}',
                                  test_type='test', duration=1, question_ids_json='[]', taken_at=now))
    db.session.commit()
    assert test_access_lock(free_user, a.id)[0] is True        # A is used up ...
    assert test_access_lock(free_user, b.id)[0] is False       # ... B still has its own 2
    _login(client, free_user.email)
    html = client.get('/dashboard').get_data(as_text=True)
    assert html.count('OWNCNT1') >= 1 and '<b>0</b>/2' in html and '<b>2</b>/2' in html     # one card, a counter on each test row
    TestResult.query.delete()
    db.session.commit()
