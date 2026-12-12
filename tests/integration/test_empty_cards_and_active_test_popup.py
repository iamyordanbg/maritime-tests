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
    for model in (PromoGrant, GoldGrant, PlanGrant, PromoCode):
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
