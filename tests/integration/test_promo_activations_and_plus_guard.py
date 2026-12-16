"""Plans & Promo: всеки потребител, активирал код с много активации, е отделен ред;
валиден Basic/Plus не се презаписва от промо код и през Библиотеката."""
import re
from datetime import datetime, timedelta

import pytest

from app.models.gold_grant import GoldGrant
from app.models.promo import PromoCode
from app.models.promo_grant import PromoGrant
from app.models.user import User

AJAX = {'X-Requested-With': 'XMLHttpRequest'}


@pytest.fixture(autouse=True)
def _cleanup(db):
    yield
    db.session.rollback()
    for model in (PromoGrant, GoldGrant, PromoCode):
        model.query.delete()
    db.session.commit()


def _login(client, email, password):
    client.post('/login', data={'email': email, 'password': password}, headers=AJAX)


def test_every_activator_of_a_multiple_code_is_a_row(client, db, admin_user, free_user, gold_user):
    now = datetime.utcnow()
    promo = PromoCode(code='MULTI001', is_custom=True, plan='gold', usage_limit_type='multiple', used_count=2,
                      is_used=False, used_by=gold_user.email, used_at=now, expires_at=now + timedelta(days=5))
    db.session.add(promo)
    for u in (free_user, gold_user):
        db.session.add(PromoGrant(user_id=u.id, test_ids='[1]', quota=10, activated_at=now,
                                  expires_at=now + timedelta(days=3), promo_code='MULTI001'))
    db.session.commit()
    _login(client, admin_user.email, 'Admin123')
    html = client.get('/admin/promos').get_data(as_text=True)
    assert free_user.email in html and gold_user.email in html          # not only the last activator
    assert html.count('MULTI001') >= 3                                  # the code row + 2 activations
    only_free = client.get('/admin/promos?q=' + free_user.email).get_data(as_text=True)
    assert free_user.email in only_free


def test_single_code_stays_one_row(client, db, admin_user, gold_user):
    now = datetime.utcnow()
    db.session.add(PromoCode(code='SINGLE01', is_custom=True, plan='gold', usage_limit_type='single', used_count=1,
                             is_used=True, used_by=gold_user.email, used_at=now, expires_at=now + timedelta(days=5)))
    db.session.add(PromoGrant(user_id=gold_user.id, test_ids='[1]', quota=10, activated_at=now,
                              expires_at=now + timedelta(days=3), promo_code='SINGLE01'))
    db.session.commit()
    _login(client, admin_user.email, 'Admin123')
    html = client.get('/admin/promos').get_data(as_text=True)
    html = html[html.index('id="promoTable"'):]                          # the Plans & Promo table (not the generated codes one)
    assert len(re.findall(r'>\s*SINGLE01\s*(?:<span|</td>)', html)) == 1       # one row: no separate activation row


def test_library_activation_is_blocked_by_an_active_plus_or_basic(client, db, basic_user):
    from app.models.test import Test
    now = datetime.utcnow()
    basic_user.plan_expires_at = now + timedelta(days=5)
    promo = PromoCode(code='LIBGUARD', is_custom=True, plan='gold', usage_limit_type='multiple',
                      expires_at=now + timedelta(days=5))
    db.session.add(promo)
    db.session.commit()
    test = Test.query.first()
    _login(client, basic_user.email, 'Test123')
    with client.session_transaction() as s:
        s['activate_flow'] = {'code': 'LIBGUARD'}
        s['gold_first_test_id'] = test.id
    r = client.post('/library/select', json={'test_id': test.id})
    assert r.status_code == 400 and 'active Basic plan' in r.get_json()['message']
    assert PromoGrant.query.count() == 0 and User.query.get(basic_user.id).plan == 'basic'
    r = client.post('/library/gold-finish', json={})
    assert r.status_code == 400 and 'active Basic plan' in r.get_json()['message']
    assert PromoGrant.query.count() == 0


def test_a_code_can_be_used_once_per_account(client, db, free_user, gold_user):
    """A Multiple code is open to many accounts, but each account gets it only once (all three entry points)."""
    from app.models.test import Test
    import json
    now = datetime.utcnow()
    promo = PromoCode(code='ONCEPER1', is_custom=True, plan='gold', usage_limit_type='multiple', topics_allowed=1,
                      expires_at=now + timedelta(days=5))
    t = Test(title='T1', level='Operational Level', category='deck', is_demo=False,
             questions_json=json.dumps([{"id": 1, "question": "Q", "options": [{"text": "A", "isCorrect": True}]}]))
    db.session.add_all([promo, t])
    db.session.commit()

    _login(client, free_user.email, 'Test123')
    # 1st time: the code is accepted and the test is picked in the Library
    assert client.get('/activate?code=ONCEPER1').status_code == 302
    r = client.post('/library/select', json={'test_id': t.id})
    assert r.get_json()['success']
    assert PromoGrant.query.filter_by(user_id=free_user.id, promo_code='ONCEPER1').count() == 1

    # 2nd time, same account: refused at the entry, in the Library and at the confirm step
    r = client.get('/activate?code=ONCEPER1')
    assert r.status_code == 200 and 'already used this code' in r.get_data(as_text=True)
    with client.session_transaction() as s:
        s['activate_flow'] = {'code': 'ONCEPER1'}
    r = client.post('/library/select', json={'test_id': t.id})
    assert r.status_code == 400 and 'already used this code' in r.get_json()['message']
    with client.session_transaction() as s:
        s['activate_flow'] = {'code': 'ONCEPER1', 'department': 'deck', 'level': 'Operational Level'}
    client.post('/activate/confirm', data={'test_ids': [str(t.id)]})
    assert PromoGrant.query.filter_by(user_id=free_user.id, promo_code='ONCEPER1').count() == 1

    # another account can still use the same Multiple code
    client.get('/logout')
    _login(client, gold_user.email, 'Test123')
    assert client.get('/activate?code=ONCEPER1').status_code == 302


def test_generated_codes_table_lists_active_first_and_keeps_deleted(client, db, admin_user):
    now = datetime.utcnow()
    db.session.add(PromoCode(code='GENACT01', is_custom=True, plan='gold', promo_name='Active one', usage_limit_type='multiple',
                             created_at=now - timedelta(days=2), expires_at=now + timedelta(days=5)))
    db.session.add(PromoCode(code='GENDEL01', is_custom=True, plan='gold', promo_name='Deleted one', is_active=False,
                             revoked_at=now, created_at=now, expires_at=now))
    db.session.add(PromoCode(code='GOLDNOT1', is_custom=False, plan='gold', created_at=now, expires_at=now + timedelta(days=5)))
    db.session.commit()
    _login(client, admin_user.email, 'Admin123')
    html = client.get('/admin/promos').get_data(as_text=True)
    table = html[html.index('id="codesTable"'):]
    table = table[:table.index('</table>')]
    assert 'GENACT01' in table and 'GENDEL01' in table and 'GOLDNOT1' not in table       # only generator codes
    assert table.index('GENACT01') < table.index('GENDEL01')                               # deleted at the bottom
    assert '>Deleted<' in table and '>Active<' in table
    assert 'id="codes_row_' in table and 'promo-delete-btn' in table
    assert table.count('promo-delete-btn') == 1                                            # a deleted code has no delete button


def test_plans_table_has_no_generated_codes_only_their_users(client, db, admin_user, free_user):
    from app.models.promo_grant import PromoGrant
    now = datetime.utcnow()
    p = PromoCode(code='GENONLY1', is_custom=True, plan='gold', usage_limit_type='multiple', created_at=now, expires_at=now + timedelta(days=5))
    db.session.add(p)
    db.session.add(PromoCode(code='GENSTAND1', is_custom=True, plan='gold', usage_limit_type='multiple', created_at=now, expires_at=now + timedelta(days=5)))
    db.session.add(PromoGrant(user_id=free_user.id, promo_code='GENONLY1', test_ids='[]', activated_at=now, expires_at=now + timedelta(days=5)))
    db.session.commit()
    _login(client, admin_user.email, 'Admin123')
    html = client.get('/admin/promos').get_data(as_text=True)
    codes = html[html.index('id="codesTable"'):]
    codes = codes[:codes.index('</table>')]
    plans = html[html.index('id="promoTable"'):]
    assert 'GENONLY1' in codes and 'GENSTAND1' in codes
    assert 'GENSTAND1' not in plans                       # an unused generated code is not a user row
    assert 'GENONLY1' in plans and free_user.email in plans   # its activation is


def test_promo_without_time_limit_never_expires_and_still_activates(client, db, admin_user, free_user):
    _login(client, admin_user.email, 'Admin123')
    base = {'duration_days': '3', 'topics_allowed': '1', 'tests_quota_override': '50', 'price': '0',
            'access_type': 'Regular tests', 'usage_limit_type': 'multiple'}
    # no_expiry: the days field is not needed and the code carries no end date
    r = client.post('/admin/promos/create', data={**base, 'no_expiry': '1', 'activation_window_days': ''})
    code = r.get_json()['code']
    p = PromoCode.query.filter_by(code=code).one()
    assert p.expires_at is None and p.activation_window_days is None
    # without the tick the days are still required
    r = client.post('/admin/promos/create', data={**base, 'activation_window_days': ''})
    assert r.status_code == 400 and 'Active period' in r.get_json()['error']
    # the code still opens the activation flow for a user (no end date to compare)
    client.get('/logout')
    _login(client, free_user.email, 'Test123')
    assert client.get(f'/activate?code={code}').status_code == 302


def test_admin_can_delete_one_users_activation_and_the_code_stays(client, db, admin_user, free_user):
    from app.models.promo_grant import PromoGrant
    now = datetime.utcnow()
    p = PromoCode(code='DELACT1', is_custom=True, plan='gold', usage_limit_type='multiple', created_at=now, expires_at=now + timedelta(days=5))
    db.session.add(p)
    g = PromoGrant(user_id=free_user.id, promo_code='DELACT1', test_ids='[]', activated_at=now, expires_at=now + timedelta(days=5))
    db.session.add(g)
    db.session.commit()
    _login(client, admin_user.email, 'Admin123')
    html = client.get('/admin/promos').get_data(as_text=True)
    plans = html[html.index('id="promoTable"'):]
    assert f'data-grantid="{g.id}"' in plans and 'promo-deletegrant-btn' in plans       # the activation row has its delete button
    assert client.post(f'/admin/grants/promo/{g.id}/delete').get_json()['success']
    db.session.expire_all()
    assert PromoGrant.query.get(g.id).expires_at <= datetime.utcnow() and PromoGrant.query.get(g.id).revoked_at is not None
    assert PromoCode.query.filter_by(code='DELACT1').one().revoked_at is None            # the code itself is untouched
    plans = client.get('/admin/promos').get_data(as_text=True)
    plans = plans[plans.index('id="promoTable"'):]
    assert free_user.email not in plans.split('</table>')[0] or f'data-grantid="{g.id}"' not in plans    # the row is gone from the list
    assert client.post('/admin/grants/nope/1/delete').status_code == 404


def test_expired_code_can_be_deleted_from_the_codes_table_and_users_keep_their_access(client, db, admin_user, free_user):
    from app.models.promo_grant import PromoGrant
    now = datetime.utcnow()
    p = PromoCode(code='EXPDEL1', is_custom=True, plan='gold', usage_limit_type='multiple', created_at=now - timedelta(days=9),
                  expires_at=now - timedelta(days=1))
    g = PromoGrant(user_id=free_user.id, promo_code='EXPDEL1', test_ids='[]', activated_at=now - timedelta(days=2), expires_at=now + timedelta(days=5))
    db.session.add_all([p, g])
    db.session.commit()
    _login(client, admin_user.email, 'Admin123')
    html = client.get('/admin/promos').get_data(as_text=True)
    codes = html[html.index('id="codesTable"'):]
    codes = codes[:codes.index('</table>')]
    assert 'data-keepaccess="1"' in codes and f'data-promoid="{p.id}"' in codes          # an expired code has its delete button
    assert client.post(f'/admin/promos/{p.id}/delete?keep_access=1').get_json()['success']
    db.session.expire_all()
    assert PromoCode.query.get(p.id).revoked_at is not None
    assert PromoGrant.query.get(g.id).expires_at > datetime.utcnow()                      # the user who activated it still has access
    html = client.get('/admin/promos').get_data(as_text=True)
    codes = html[html.index('id="codesTable"'):]
    assert 'Deleted' in codes[:codes.index('</table>')]
