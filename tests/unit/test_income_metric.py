"""Admin income metric = real money only: live Stripe payments ('cs_live_...'); sandbox ('cs_test_...') never count."""
from datetime import datetime
from app.models.payment import Payment
from app.services.stats import _calc_income


def _pay(db, user, amount, net, session_id, revoked=False):
    p = Payment(user_id=user.id, plan='basic', amount=amount, net_amount=net, stripe_session_id=session_id,
                revoked_at=datetime.utcnow() if revoked else None)
    db.session.add(p)
    db.session.commit()
    return p


def test_only_live_payments_count(db, free_user):
    made = [_pay(db, free_user, 19.99, 19.0, 'cs_live_a'),
            _pay(db, free_user, 39.99, 39.0, 'cs_test_b'),                 # sandbox: never counts
            _pay(db, free_user, 10.0, 9.5, 'cs_live_c', revoked=True)]     # revoked access, money was received
    try:
        total, month = _calc_income()
        assert total == 28.5 and month == 28.5
    finally:
        for p in made:
            db.session.delete(p)
        db.session.commit()


def test_zero_with_only_sandbox_payments(db, free_user):
    made = [_pay(db, free_user, 2000.0, 1950.0, 'cs_test_x'), _pay(db, free_user, 5.0, 4.0, '')]
    try:
        assert _calc_income() == (0.0, 0.0)
    finally:
        for p in made:
            db.session.delete(p)
        db.session.commit()


def test_zero_without_payments(db):
    assert _calc_income() == (0.0, 0.0)
