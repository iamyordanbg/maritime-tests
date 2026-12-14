"""
app/services/stripe.py
======================
Stripe интеграция — Checkout Session, webhook обработка.
"""

import os
import stripe
from flask import current_app
from datetime import datetime

from app.extensions import db
from app.models.user import User
from app.models.payment import Payment
from app.services.plans import activate_plan, generate_gold_promos, get_plan_config

PLAN_PRICES = {'basic': 19.99, 'plus': 39.99, 'gold': 299.99}


def _stripe():
    stripe.api_key = current_app.config.get('STRIPE_SECRET_KEY') or os.environ.get('STRIPE_SECRET_KEY')
    return stripe


# ---------------------------------------------------------------------------
# Checkout Session
# ---------------------------------------------------------------------------

def create_checkout_session(user, plan_name: str, success_url: str, cancel_url: str) -> str | None:
    config = get_plan_config(plan_name)
    if not config:
        return None

    s = _stripe()

    try:
        session = s.checkout.Session.create(
            payment_method_types=['card'],
            mode='payment',
            customer_email=user.email,
            line_items=[{
                'price_data': {
                    'currency': config['currency'],
                    'unit_amount': int(config['price'] * 100),
                    'product_data': {
                        'name': f"MARADTEST.COM — {config['name']}",
                        'description': config['description'],
                    },
                },
                'quantity': 1,
            }],
            metadata={
                'user_id':   str(user.id),
                'plan_name': plan_name,
            },
            success_url=success_url,
            cancel_url=cancel_url,
        )
        return session.url

    except stripe.error.StripeError as e:
        current_app.logger.error(f"Stripe checkout error: {e}")
        return None


# ---------------------------------------------------------------------------
# Webhook
# ---------------------------------------------------------------------------

def construct_webhook_event(payload: bytes, sig_header: str):
    s = _stripe()
    webhook_secret = current_app.config.get('STRIPE_WEBHOOK_SECRET') or os.environ.get('STRIPE_WEBHOOK_SECRET')
    return s.Webhook.construct_event(payload, sig_header, webhook_secret)


def handle_webhook_event(event: dict) -> tuple[bool, str]:
    event_type = event.get('type')
    if event_type == 'checkout.session.completed':
        return _handle_checkout_completed(event['data']['object'])
    return True, f"Event {event_type} ignored"


def _get_stripe_fee_and_net(payment_intent_id: str) -> tuple[float, float]:
    """
    Взима точната Stripe такса и нетната сума от balance_transaction.
    Връща (stripe_fee, net_amount) в EUR.
    """
    try:
        s = _stripe()
        pi = s.PaymentIntent.retrieve(payment_intent_id, expand=['latest_charge.balance_transaction'])
        bt = pi.latest_charge.balance_transaction
        fee = round(bt.fee / 100, 2)
        net = round(bt.net / 100, 2)
        return fee, net
    except Exception as e:
        current_app.logger.warning(f"Could not fetch balance_transaction: {e}")
        return 0.0, 0.0


def _record_payment(user: User, plan_name: str, session: dict, amount: float = None) -> Payment:
    """Записва плащането с брутна сума, Stripe такса и нетна сума. Връща записа."""
    if amount is None:
        amount = PLAN_PRICES.get(plan_name, 0)
    payment_intent_id = session.get('payment_intent', '')

    stripe_fee, net_amount = _get_stripe_fee_and_net(payment_intent_id)

    p = Payment(
        user_id               = user.id,
        plan                  = plan_name,
        amount                = amount,
        stripe_fee            = stripe_fee,
        net_amount            = net_amount if net_amount > 0 else round(amount - (amount * 0.029 + 0.30), 2),
        stripe_payment_intent = payment_intent_id,
        stripe_session_id     = session.get('id', ''),
        paid_at               = datetime.utcnow(),
    )
    db.session.add(p)
    return p


def verify_and_grant_checkout_session(session_id: str) -> tuple[bool, str]:
    """
    Fallback за /billing/success: Stripe webhook-ът е ФИКСИРАН URL,
    конфигуриран веднъж в Stripe Dashboard (сочи само към production) -
    плащане, инициирано от Railway PR preview среда, никога не получава
    webhook event там (Stripe не познава PR-14 динамично). Резултат:
    потребителят вижда 'успешно плащане' (redirect работи), но планът
    никога не се grant-ва в PR-14 базата, защото единствената грант-логика
    досега беше webhook-only.

    Тази функция verify-ва checkout session-а директно през Stripe API
    (payment_status == 'paid') и извиква СЪЩАТА идемпотентна
    _handle_checkout_completed() логика, каквато ползва webhook-ът -
    безопасно е да се извика и от webhook, И от success page за един и
    същ session_id: Payment.stripe_session_id проверката за дублиране
    гарантира, че планът се grant-ва само ВЕДНЪЖ, независимо кой път
    стигне пръв.
    """
    if not session_id:
        return False, "Missing session_id"
    try:
        s = _stripe()
        session = s.checkout.Session.retrieve(session_id)
    except Exception as e:
        current_app.logger.warning(f"Could not retrieve checkout session {session_id}: {e}")
        return False, f"Stripe retrieve error: {e}"

    if session.get('payment_status') != 'paid':
        return False, f"Payment not completed (status={session.get('payment_status')})"

    return _handle_checkout_completed(session)


def _handle_checkout_completed(session: dict) -> tuple[bool, str]:
    metadata       = session.get('metadata', {})
    user_id        = metadata.get('user_id')
    plan_name      = metadata.get('plan_name')
    payment_intent = session.get('payment_intent', '')
    session_id     = session.get('id', '')

    if not user_id or not plan_name:
        return False, "Missing metadata"

    # Проверяваме дали вече е обработен този session
    if session_id:
        from app.models.payment import Payment
        already = Payment.query.filter_by(stripe_session_id=session_id).first()
        if already:
            current_app.logger.info(f"Webhook session {session_id} already processed, skipping")
            return True, f"Session {session_id} already processed"

    user = User.query.get(int(user_id))
    if not user:
        # Потребителят може да е пресъздаден — търсим по имейл от session
        customer_email = session.get('customer_email') or session.get('customer_details', {}).get('email')
        if customer_email:
            user = User.query.filter_by(email=customer_email).first()
        if not user:
            return False, f"User {user_id} not found"

    try:
        if plan_name == 'all_mistakes':
            # Платен достъп до решаване на All Mistakes за един тест (не е абонаментен план).
            from app.services.all_mistakes_pass import grant_pass
            from app.services.all_mistakes_pass import price_for
            pay_row = _record_payment(user, plan_name, session, amount=price_for(metadata.get('am_kind')))
            db.session.flush()
            test_id = int(metadata.get('test_id') or 0)
            if not test_id:
                db.session.rollback()
                return False, "Missing test_id"
            ps = grant_pass(user, test_id, payment_id=pay_row.id)
            db.session.commit()
            try:
                from app.services.email import send_all_mistakes_activated, send_admin_new_payment
                from app.models.test import Test
                t = Test.query.get(test_id)
                send_all_mistakes_activated(user.email, user.name, t.title if t else 'your test', ps.expires_at, ps.quota)
                send_admin_new_payment(user.name, user.email, plan_name)
            except Exception as e:
                current_app.logger.warning(f"All Mistakes email failed: {e}")
            return True, f"All Mistakes access granted for user {user.id}"

        if plan_name == 'promo_code':
            # A promo code that has a price: the payment is recorded and the code's activation starts (services/promo_payment.py).
            from app.services.promo_payment import handle_code_payment
            return handle_code_payment(user, session)

        if plan_name == 'gold':
            # ВАЖНО: не ъпгрейдваме автоматично акаунта на купувача тук.
            # Gold плащането купува 10 промокода за раздаване — самият купувач
            # получава достъп само ако сам активира един от своите кодове през /activate,
            # точно като всеки друг получател на код.
            codes = generate_gold_promos(user, payment_intent)
            _record_payment(user, plan_name, session)
            db.session.commit()

            try:
                from app.services.email import send_gold_promo_codes, send_admin_new_payment
                from app.models.promo import PromoCode as _PC
                from app.models.payment import Payment as _Payment
                first_promo = _PC.query.filter_by(stripe_payment_intent=payment_intent).first()
                codes_expiry = first_promo.expires_at if first_promo else None
                email_sent = send_gold_promo_codes(user.email, user.name, codes, codes_expiry)
                send_admin_new_payment(user.name, user.email, 'gold')

                # Официален запис, че кодовете са изпратени на платеца
                pay_row = _Payment.query.filter_by(stripe_payment_intent=payment_intent).first()
                if pay_row and email_sent:
                    pay_row.promo_email_sent = True
                    pay_row.promo_email_sent_at = datetime.utcnow()
                    db.session.commit()
            except Exception as e:
                current_app.logger.warning(f"Gold promo email failed: {e}")

            return True, f"Gold: {len(codes)} promo codes generated for user {user_id}"

        else:
            pay_row = _record_payment(user, plan_name, session)
            db.session.flush()  # за да имаме pay_row.id преди activate_plan
            activate_plan(user, plan_name, payment_id=pay_row.id if pay_row else None)
            db.session.commit()

            try:
                from app.services.email import send_plan_activated, send_admin_new_payment
                send_plan_activated(user.email, user.name, plan_name)
                send_admin_new_payment(user.name, user.email, plan_name)
            except Exception as e:
                current_app.logger.warning(f"Plan activation email failed: {e}")

            return True, f"Plan {plan_name} activated for user {user_id}"

    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Webhook handler error: {e}")
        return False, str(e)
