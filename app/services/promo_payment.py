"""Promo codes that have a price: the account pays that price through Stripe first, then the code's conditions (tests, days, quota) apply.

Only generated (Custom) codes carry a price; a code bought as Gold is already paid. A payment is a Payment row with plan='promo_code'
and the code it bought; the activation starts when the payment is confirmed (webhook or the success page - whichever comes first).
"""
from flask import current_app

from app.extensions import db
from app.models.payment import Payment

PAYMENT_PLAN = 'promo_code'
CURRENCY = 'eur'


def code_price(promo):
    """The price (EUR) the account must pay to use the code, 0 when the code is free."""
    return float(promo.price or 0) if promo.is_custom else 0.0


def has_paid_for_code(user_id, code):
    return Payment.query.filter_by(user_id=user_id, plan=PAYMENT_PLAN, promo_code=code, revoked_at=None).first() is not None


def needs_payment(user, promo):
    return code_price(promo) > 0 and not has_paid_for_code(user.id, promo.code)


def create_code_checkout_session(user, promo, success_url, cancel_url):
    """Stripe Checkout for the code's price; returns the page URL or None when Stripe could not be reached."""
    from app.services.stripe import _stripe, stripe
    try:
        session = _stripe().checkout.Session.create(
            payment_method_types=['card'], mode='payment', customer_email=user.email,
            line_items=[{'price_data': {
                'currency': CURRENCY, 'unit_amount': int(round(code_price(promo) * 100)),
                'product_data': {'name': f'MARADTEST.COM — Promo code {promo.code}'},
            }, 'quantity': 1}],
            metadata={'user_id': str(user.id), 'plan_name': PAYMENT_PLAN, 'promo_code': promo.code},
            success_url=success_url, cancel_url=cancel_url,
        )
        return session.url
    except stripe.error.StripeError as e:
        current_app.logger.error(f'Stripe promo code checkout error: {e}')
        return None


def handle_code_payment(user, session):
    """A confirmed payment for a code: record it and start the activation (the code's grant, empty until tests are picked).
    Called by the Stripe handler; the caller guards against the same session being processed twice."""
    from app.models.promo import PromoCode
    from app.routes.activate import _get_valid_promo, paid_plan_block_message, code_already_used_message
    from app.services.promo_activation import pending_code_grant, start_code_activation
    from app.services.stripe import _record_payment
    code = (session.get('metadata') or {}).get('promo_code') or ''
    promo = PromoCode.query.filter_by(code=code).first()
    if not promo:
        return False, f'Promo code {code} not found'
    pay = _record_payment(user, PAYMENT_PLAN, session, amount=round((session.get('amount_total') or 0) / 100, 2) or code_price(promo))
    pay.promo_code = code
    valid = _get_valid_promo(code)
    from datetime import datetime
    if valid and not pending_code_grant(user.id, code) and not paid_plan_block_message(user, datetime.utcnow()) \
            and not code_already_used_message(user, valid):
        start_code_activation(user, valid)
    else:
        current_app.logger.warning(f'Promo code {code} paid by user {user.id} but could not be activated (invalid, used or blocked) - check for a refund')
    db.session.commit()
    return True, f'Promo code {code} paid by user {user.id}'
