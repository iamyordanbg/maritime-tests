"""The generator's "offline solving" box: only a Custom Promo created with it gives tests to the Windows program."""
import json
from datetime import datetime, timedelta

import pytest

from app.models.gold_grant import GoldGrant
from app.models.promo import PromoCode
from app.models.promo_grant import PromoGrant
from app.services import desktop as svc
from app.services.all_mistakes import apply_promo_flags


@pytest.fixture(autouse=True)
def _clean(db):
    """The database lives for the whole test session: remove what these tests add, or the next free_user inherits the grants."""
    yield
    db.session.rollback()
    for model in (PromoGrant, GoldGrant, PromoCode):
        model.query.delete()
    db.session.commit()


def _grant(db, model, user, test_id, **kw):
    now = datetime.utcnow()
    g = model(user_id=user.id, test_ids=json.dumps([test_id]), quota=10, activated_at=now - timedelta(days=1),
              expires_at=now + timedelta(days=30), **kw)
    db.session.add(g)
    db.session.commit()
    return g


def _ids(user):
    return [e['id'] for e in svc.offline_entries(user)]


def test_the_box_is_copied_to_the_activation(app):
    grant = PromoGrant()
    apply_promo_flags(grant, PromoCode(offline=True))
    assert grant.offline is True
    apply_promo_flags(grant, PromoCode(offline=False))
    assert grant.offline is False


def test_promo_is_offline_only_with_the_box(app, db, free_user, regular_test):
    g = _grant(db, PromoGrant, free_user, regular_test.id)
    assert _ids(free_user) == []
    g.offline = True
    db.session.commit()
    assert _ids(free_user) == [regular_test.id]


def test_promo_without_the_box_does_not_hide_a_paid_gold(app, db, free_user, regular_test):
    _grant(db, PromoGrant, free_user, regular_test.id)
    _grant(db, GoldGrant, free_user, regular_test.id)
    assert _ids(free_user) == [regular_test.id]


def test_generator_saves_the_box(app, client, admin_user):
    ajax = {'X-Requested-With': 'XMLHttpRequest'}
    client.post('/login', data={'email': 'admin@test.bg', 'password': 'Admin123'}, headers=ajax)
    form = {'access_type': 'Regular tests', 'price': '0', 'duration_days': '30', 'activation_window_days': '', 'no_expiry': '1',
            'topics_allowed': '1', 'tests_quota_override': '10', 'usage_limit_type': 'single'}
    for value in ('1', '0'):
        data = client.post('/admin/promos/create', data=dict(form, offline=value), headers=ajax).get_json()
        assert data['success'], data
        assert PromoCode.query.filter_by(code=data['code']).one().offline is (value == '1')
