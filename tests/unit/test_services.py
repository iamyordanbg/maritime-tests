"""
tests/unit/test_services.py
===========================
Unit тестове за services/plans.py
"""

import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock
from app.services.plans import (
    PLANS, get_plan_config, activate_plan, get_plan_display, plan_end
)


class TestPlanConfig:

    def test_all_plans_exist(self):
        for name in ['basic', 'plus', 'gold']:
            assert get_plan_config(name) is not None

    def test_invalid_plan_returns_none(self):
        assert get_plan_config('nonexistent') is None

    def test_gold_promo_codes(self):
        assert PLANS['gold']['promo_codes'] == 10

    def test_all_plans_have_features(self):
        for name, config in PLANS.items():
            assert len(config['features']) > 0


class TestActivatePlan:

    def test_activate_basic(self, free_user, db):
        result = activate_plan(free_user, 'basic')
        db.session.commit()
        assert result is True
        assert free_user.plan == 'basic'
        assert free_user.is_active is True
        assert free_user.plan_expires_at is not None

    def test_activate_plus(self, free_user, db):
        activate_plan(free_user, 'plus')
        db.session.commit()
        assert free_user.plan == 'plus'

    def test_activate_invalid_plan(self, free_user):
        result = activate_plan(free_user, 'nonexistent')
        assert result is False

    def test_expiry_is_the_same_day_of_the_next_month(self, free_user, db):
        activate_plan(free_user, 'basic')
        db.session.commit()
        assert free_user.plan_expires_at.date() == plan_end('basic', datetime.utcnow()).date()

    def test_end_of_month(self):
        assert plan_end('basic', datetime(2027, 1, 31)) == datetime(2027, 2, 28)
        assert plan_end('gold', datetime(2026, 12, 31)) == datetime(2027, 9, 30)


class TestGetPlanDisplay:

    def test_free_user_display(self, free_user):
        display = get_plan_display(free_user)
        assert display['plan'] == 'free'
        assert display['is_active'] is False

    def test_basic_user_display(self, basic_user):
        display = get_plan_display(basic_user)
        assert display['plan'] == 'basic'
        assert display['is_active'] is True


def test_unused_gold_code_past_activation_deadline_is_marked_expired(app):
    from datetime import datetime, timedelta
    from werkzeug.security import generate_password_hash
    from app.extensions import db
    from app.models.user import User
    from app.models.payment import Payment
    from app.models.promo import PromoCode
    from app.services.usage import build_billing_data
    with app.app_context():
        u = User(name="Gold Buyer", email="goldbuyer@test.bg", password=generate_password_hash("x"), plan="free", email_verified=True)
        db.session.add(u); db.session.commit()
        db.session.add(Payment(user_id=u.id, plan='gold', amount=299.99, stripe_payment_intent='pi_exp_test'))
        now = datetime.utcnow()
        for i, exp in enumerate((now - timedelta(days=1), now + timedelta(days=1))):
            db.session.add(PromoCode(code=f"EXPTST{i}", client_name="x", access_type='gold', price=0, is_active=True,
                                     is_used=False, expires_at=exp, stripe_payment_intent='pi_exp_test'))
        db.session.commit()
        try:
            payments, _ = build_billing_data(u)
            gold = [p for p in payments if p['plan'] == 'gold'][0]
            flags = {c['code']: c['is_expired'] for c in gold['codes']}
            assert flags == {'EXPTST0': True, 'EXPTST1': False}
        finally:
            PromoCode.query.filter(PromoCode.code.like('EXPTST%')).delete(synchronize_session=False)
            Payment.query.filter_by(user_id=u.id).delete()
            User.query.filter_by(id=u.id).delete()
            db.session.commit()
