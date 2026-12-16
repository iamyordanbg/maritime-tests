"""A promo code with a price: the account is sent to Stripe first; the code's conditions apply after the payment."""
import json
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

from app.models.gold_grant import GoldGrant
from app.models.payment import Payment
from app.models.promo import PromoCode
from app.models.promo_grant import PromoGrant
from app.models.test import Test


@pytest.fixture(autouse=True)
def _cleanup(db):
    yield
    db.session.rollback()
    for model in (PromoGrant, GoldGrant, Payment, PromoCode):
        model.query.delete()
    db.session.commit()


def _login(client, email):
    client.post('/login', data={'email': email, 'password': 'Test123'}, headers={'X-Requested-With': 'XMLHttpRequest'})


def _code(db, price, code='PAIDCODE1', **kw):
    p = PromoCode(code=code, is_custom=True, plan='gold', usage_limit_type='multiple', topics_allowed=1, duration_days=5,
                  tests_quota_override=30, price=price, expires_at=datetime.utcnow() + timedelta(days=9), **kw)
    db.session.add(p)
    db.session.commit()
    return p


def _paid_session(user, code, sid='cs_test_promo1'):
    return {'id': sid, 'payment_intent': 'pi_x', 'amount_total': 1250,
            'metadata': {'user_id': str(user.id), 'plan_name': 'promo_code', 'promo_code': code}}


@patch('app.services.stripe.stripe')
def test_entering_a_priced_code_goes_to_stripe_with_its_price_and_creates_nothing(mock_stripe, client, db, free_user):
    _code(db, 12.5)
    mock_stripe.checkout.Session.create.return_value = MagicMock(url='https://checkout.stripe.com/pay/x')
    _login(client, free_user.email)
    r = client.get('/activate?code=PAIDCODE1')
    assert r.status_code == 302 and r.location.startswith('https://checkout.stripe.com')
    kw = mock_stripe.checkout.Session.create.call_args.kwargs
    assert kw['line_items'][0]['price_data']['unit_amount'] == 1250 and kw['line_items'][0]['price_data']['currency'] == 'eur'
    assert kw['metadata'] == {'user_id': str(free_user.id), 'plan_name': 'promo_code', 'promo_code': 'PAIDCODE1'}
    assert PromoGrant.query.count() == 0 and PromoCode.query.filter_by(code='PAIDCODE1').one().used_count in (0, None)


def test_free_code_does_not_go_to_stripe(client, db, free_user):
    _code(db, 0, code='FREECODE1')
    _login(client, free_user.email)
    r = client.get('/activate?code=FREECODE1')
    assert r.status_code == 302 and 'stripe' not in r.location and PromoGrant.query.count() == 1


def test_payment_starts_the_activation_once_and_the_success_page_continues_in_the_library(client, db, free_user):
    from app.services import stripe as stripe_service
    _code(db, 12.5)
    _login(client, free_user.email)
    sess = _paid_session(free_user, 'PAIDCODE1')
    assert stripe_service._handle_checkout_completed(sess)[0]
    assert stripe_service._handle_checkout_completed(sess)[0]            # the same payment twice (webhook + success page)
    pay = Payment.query.filter_by(user_id=free_user.id).one()
    assert pay.plan == 'promo_code' and pay.promo_code == 'PAIDCODE1' and pay.amount == 12.5
    grant = PromoGrant.query.filter_by(user_id=free_user.id, promo_code='PAIDCODE1').one()
    assert grant.test_id_list() == [] and PromoCode.query.filter_by(code='PAIDCODE1').one().used_count == 1
    with patch('app.services.stripe.verify_and_grant_checkout_session', return_value=(True, 'ok')):
        r = client.get('/billing/success?session_id=cs_x&plan=promo_code&code=PAIDCODE1')
    assert r.status_code == 302 and r.location.endswith('/library')
    html = client.get('/dashboard').get_data(as_text=True)
    assert 'dash-testcard--empty' in html and 'PAIDCODE1' in html      # the paid code waits for its tests as an empty card


def test_an_unpaid_priced_code_cannot_be_used_through_the_library_or_confirm(client, db, free_user):
    _code(db, 12.5)
    t = Test(title='T1', level='Operational Level', category='deck', is_demo=False,
             questions_json=json.dumps([{"id": 1, "question": "Q", "options": [{"text": "A", "isCorrect": True}]}]))
    db.session.add(t)
    db.session.commit()
    _login(client, free_user.email)
    with client.session_transaction() as s:
        s['activate_flow'] = {'code': 'PAIDCODE1'}
    r = client.post('/library/select', json={'test_id': t.id})
    assert r.status_code == 400 and 'has a price' in r.get_json()['message']
    assert PromoGrant.query.count() == 0
