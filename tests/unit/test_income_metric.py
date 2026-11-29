"""Admin income metric: sums real payments only; a payment whose access was revoked is not counted."""
from datetime import datetime
from app.models.payment import Payment
from app.services.stats import _calc_income


def _pay(db, user, amount, net, revoked=False):
    p = Payment(user_id=user.id, plan='basic', amount=amount, net_amount=net,
                revoked_at=datetime.utcnow() if revoked else None)
    db.session.add(p)
    db.session.commit()
    return p


def test_income_counts_only_non_revoked(db, free_user):
    made = [_pay(db, free_user, 19.99, 19.0), _pay(db, free_user, 39.99, 39.0, revoked=True)]
    try:
        total, month = _calc_income()
        assert total == 19.0 and month == 19.0
    finally:
        for p in made:
            db.session.delete(p)
        db.session.commit()


def test_income_zero_without_payments(db):
    assert _calc_income() == (0.0, 0.0)
