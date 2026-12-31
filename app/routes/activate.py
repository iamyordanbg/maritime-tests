"""
app/routes/activate.py
=======================
/activate — активиране на Gold промокод.

Стъпки:
  1. GET  /activate?code=GOLD-XXXX        — валидира кода, пита за login ако трябва
  2. POST /activate/department            — избор на департмент (deck/engine)
  3. POST /activate/level                 — избор на level (Operational/Management)
  4. POST /activate/confirm               — потвърждение на 2-та теста → активира плана
"""

import json
from io import BytesIO
from datetime import datetime, timedelta

from flask import Blueprint, render_template, request, redirect, url_for, flash, session, Response, abort, current_app

from app.extensions import db
from app.services.i18n import translate
from app.models.user import User
from app.models.test import Test
from app.models.promo import PromoCode
from app.services.plans import promo_grace_days, custom_limit_reached

activate_bp = Blueprint('activate', __name__)

PROMO_SESSION_KEY = 'activate_flow'


@activate_bp.route('/qr/<code>.png')
def qr_image(code):
    """
    Хоства QR кода като реален PNG URL (не base64/data URI) —
    Gmail и повечето имейл клиенти блокират вградени data: изображения по подразбиране.
    """
    code = (code or '').strip().upper()
    promo = PromoCode.query.filter_by(code=code).first()
    if not promo:
        abort(404)

    import qrcode
    from flask import request as _request
    # Същия фикс като billing.py checkout - QR кодът трябва да сочи към
    # РЕАЛНИЯ домейн на текущата заявка (production ИЛИ PR preview), не
    # статичен production env var.
    base_url = _request.host_url.rstrip('/')
    activate_url = f"{base_url}/activate?code={code}"

    img = qrcode.make(activate_url, box_size=8, border=2)
    buf = BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return Response(buf.getvalue(), mimetype='image/png',
                     headers={'Cache-Control': 'public, max-age=86400'})


def _get_valid_promo(code: str):
    if not code:
        return None
    promo = PromoCode.query.filter_by(code=code.strip().upper()).first()
    if not promo:
        return None
    if not promo.is_active:
        return None
    # Usage лимит - зависи от usage_limit_type (single/custom/multiple),
    # не просто is_used булев флаг - позволява преизползваеми кодове.
    limit_type = promo.usage_limit_type or 'single'
    used_so_far = promo.used_count or (1 if promo.is_used else 0)
    if limit_type == 'single' and used_so_far >= 1:
        return None
    if limit_type == 'custom' and custom_limit_reached(promo, used_so_far):
        return None
    # 'multiple' - никога не блокира по брой употреби
    if promo.expires_at and promo.expires_at < datetime.utcnow():
        return None
    return promo


def paid_plan_block_message(user, now, promo=None):
    """A still valid Basic/Plus must not be overwritten by a Gold/promo activation (it would end the full access early in exchange for the
    limited 2-test one). The one rule for every activation path (/activate and the Library). The text, or None when activation is allowed."""
    if user.plan in ('basic', 'plus') and user.plan_expires_at and user.plan_expires_at > now:
        return translate(
            'You have an active {plan} plan with {days} days left. Activating a code now would end your current plan early. '
            'Wait until your {plan} plan expires on {date}, or contact support and we will activate it manually.'
        ).format(plan=user.plan.capitalize(), days=(user.plan_expires_at - now).days, date=user.plan_expires_at.strftime('%d.%m.%Y'))
    if promo and not promo.is_custom:          # a second Gold account would open a second department
        from app.services.department_access import active_doors
        running = next(iter(active_doors(user)), None)
        if running:
            return translate('You already have an active Gold plan until {date}. Give this code to another person or use it after that.').format(date=running.expires_at.strftime('%d.%m.%Y'))
    return None


def code_unpaid_message(user, promo):
    """A code with a price is used only after it is paid through Stripe. The text, or None when the code is free or already paid."""
    from app.services.promo_payment import needs_payment
    if needs_payment(user, promo):
        return translate('This code has a price. Pay it first, then the code can be used.')
    return None


def code_already_used_message(user, promo):
    """Every code can be used by one account only once. The text, or None when this account has not used the code yet."""
    from app.utils.grants import user_has_used_code
    if user_has_used_code(user.id, promo.code):
        return translate('You have already used this code. Each code can be used only once per account.')
    return None


@activate_bp.route('/activate')
def activate_start():
    code = (request.args.get('code') or '').strip().upper()
    promo = _get_valid_promo(code)

    if not code:
        return render_template('activate/enter_code.html')

    if not promo:
        flash('Invalid, used or expired code.', 'error')
        return render_template('activate/enter_code.html')

    if 'user_id' not in session:
        # Запазваме кода и пращаме към login/register — после се връщаме тук
        session['pending_activation_code'] = code
        flash('Log in or register to activate the code.', 'warning')
        return redirect(url_for('auth.index') + '?login=1')

    # Ако кодът е ограничен до конкретен имейл - само той може да го активира.
    if promo.restricted_email:
        from app.models.user import User as _User
        current_user = _User.query.get(session['user_id'])
        if not current_user or current_user.email.strip().lower() != promo.restricted_email.strip().lower():
            flash('This code is reserved for a different email address.', 'error')
            return render_template('activate/enter_code.html')

    current_user = User.query.get(session['user_id'])
    used_msg = code_already_used_message(current_user, promo) if current_user else None
    if used_msg:
        flash(used_msg, 'error')
        return render_template('activate/enter_code.html')

    # A code with a price goes through Stripe first; the activation starts when the payment is confirmed (billing.success / webhook).
    from app.services.promo_payment import needs_payment, create_code_checkout_session
    if current_user and needs_payment(current_user, promo):
        base = request.host_url.rstrip('/')
        url = create_code_checkout_session(
            current_user, promo,
            f"{base}/billing/success?session_id={{CHECKOUT_SESSION_ID}}&plan=promo_code&code={code}",
            f"{base}/activate")
        if not url:
            flash('Could not connect to Stripe. Please try again.', 'error')
            return render_template('activate/enter_code.html')
        return redirect(url)

    # The grant is made now (empty: no test yet): a user who leaves before picking a test still has the code on the dashboard as an empty card.
    from app.services.promo_activation import pending_code_grant, start_code_activation
    blocked = paid_plan_block_message(current_user, datetime.utcnow(), promo) if current_user else None
    if blocked:
        flash(blocked, 'error')
        return render_template('activate/enter_code.html')
    if current_user and not pending_code_grant(current_user.id, promo.code):
        start_code_activation(current_user, promo)
        db.session.commit()
    if not promo.is_custom:          # Gold: nothing to pick for the code, the Library asks for the department with the first test
        return redirect(url_for('dashboard.library'))

    session[PROMO_SESSION_KEY] = {'code': code}
    return redirect(url_for('dashboard.library'))


@activate_bp.route('/billing/my-codes')
def my_codes():
    if 'user_id' not in session:
        return redirect(url_for('auth.index'))

    user = User.query.get(session['user_id'])
    if not user:
        return redirect(url_for('auth.index'))

    promos = PromoCode.query.filter_by(
        created_by_user_id=user.id, plan='gold'
    ).order_by(PromoCode.id.asc()).all()

    return render_template('activate/my_codes.html', promos=promos)


@activate_bp.route('/promo/share', methods=['GET', 'POST'])
def share_promo():
    code = (request.args.get('code') or request.form.get('code') or '').strip().upper()
    promo = _get_valid_promo(code)

    if not promo:
        flash('This code can no longer be shared (it has been used or has expired).', 'error')
        return render_template('activate/share.html', code=code, promo=None)

    if request.method == 'POST':
        recipient_email = (request.form.get('recipient_email_addr') or '').strip()
        from_name = (request.form.get('sender_display_name') or 'A colleague').strip() or 'A colleague'

        if not recipient_email or '@' not in recipient_email:
            flash('Enter a valid recipient email address.', 'error')
            return render_template('activate/share.html', code=code, promo=promo)

        from app.services.email import send_shared_promo_code, send_share_confirmation
        sent = send_shared_promo_code(recipient_email, from_name, promo.code, promo.expires_at,
            promo.duration_days if promo.is_custom else None)

        if sent:
            promo.shared_to = recipient_email
            promo.shared_at = datetime.utcnow()
            promo.shared_count = (promo.shared_count or 0) + 1
            db.session.commit()
            flash(f'The code was sent to {recipient_email}.', 'success')

            # Официално потвърждение до платеца, не само popup на сайта.
            # Приоритет: логнатият в момента потребител (реалният, който натиска Share) →
            # fallback: собственикът на кода по created_by_user_id (ако споделя от линк без login).
            owner = None
            if 'user_id' in session:
                owner = User.query.get(session['user_id'])
            if not owner and promo.created_by_user_id:
                owner = User.query.get(promo.created_by_user_id)

            if owner and owner.email:
                try:
                    confirm_sent = send_share_confirmation(owner.email, promo.code, recipient_email)
                    if not confirm_sent:
                        current_app.logger.warning(
                            f"Share confirmation email failed to send to {owner.email} for code {promo.code}"
                        )
                except Exception as e:
                    current_app.logger.error(f"Share confirmation error: {e}")
            else:
                current_app.logger.warning(
                    f"No owner found for promo {promo.code} (created_by_user_id={promo.created_by_user_id}) — "
                    f"confirmation email not sent"
                )
        else:
            flash('Could not send the email. Please try again.', 'error')
        return render_template('activate/share.html', code=code, promo=promo, sent=sent)

    return render_template('activate/share.html', code=code, promo=promo)


def _user_active_department(user_id):
    """
    Връща 'deck'/'engine' ако потребителят има поне един неизтекъл
    GoldGrant ИЛИ PromoGrant, иначе None. Един акаунт = един моряк = един
    департамент в даден момент - правилото важи еднакво за Gold и Promo
    (ОТДЕЛНИ таблици, но една и съща бизнес логика за 'един департамент').
    """
    from app.models.gold_grant import GoldGrant
    from app.models.promo_grant import PromoGrant
    now = datetime.utcnow()
    grant = (GoldGrant.query
             .filter(GoldGrant.user_id == user_id, GoldGrant.expires_at > now)
             .first())
    if grant:
        return grant.department
    promo_grant = (PromoGrant.query
                   .filter(PromoGrant.user_id == user_id, PromoGrant.expires_at > now)
                   .first())
    return promo_grant.department if promo_grant else None


@activate_bp.route('/activate/department', methods=['GET', 'POST'])
def choose_department():
    flow = session.get(PROMO_SESSION_KEY)
    if not flow or 'user_id' not in session:
        return redirect(url_for('activate.activate_start'))

    promo = _get_valid_promo(flow['code'])
    if not promo:
        session.pop(PROMO_SESSION_KEY, None)
        flash('The code is no longer valid.', 'error')
        return redirect(url_for('activate.activate_start'))

    if request.method == 'POST':
        department = request.form.get('department')
        if department not in ('deck', 'engine'):
            flash('Choose a department.', 'error')
        else:
            # Един моряк подготвя правоспособност или за палубна, или за машинна команда —
            # не и за двете едновременно. Ако вече има активен grant в другия департамент,
            # блокираме тук, преди да пилее време на избор на level/тестове.
            existing_dept = _user_active_department(session['user_id'])
            if existing_dept and existing_dept != department:
                flash(
                    f'You already have active Gold access for {existing_dept.capitalize()}. '
                    f'One account can prepare for only one department (Deck or Engine) — '
                    f'not both at the same time. Wait for the current access to expire or contact support.',
                    'error'
                )
                return render_template('activate/department.html', code=promo.code)

            flow['department'] = department
            session[PROMO_SESSION_KEY] = flow
            return redirect(url_for('activate.choose_level'))

    return render_template('activate/department.html', code=promo.code)


@activate_bp.route('/activate/level', methods=['GET', 'POST'])
def choose_level():
    flow = session.get(PROMO_SESSION_KEY)
    if not flow or 'department' not in flow:
        return redirect(url_for('activate.activate_start'))

    if request.method == 'POST':
        level = request.form.get('level')
        if level not in ('Operational Level', 'Management Level'):
            flash('Choose a level.', 'error')
        else:
            flow['level'] = level
            session[PROMO_SESSION_KEY] = flow
            return redirect(url_for('activate.confirm'))

    return render_template('activate/level.html', department=flow['department'])


@activate_bp.route('/activate/confirm', methods=['GET', 'POST'])
def confirm():
    flow = session.get(PROMO_SESSION_KEY)
    if not flow or 'level' not in flow:
        return redirect(url_for('activate.activate_start'))

    promo = _get_valid_promo(flow['code'])
    if not promo:
        session.pop(PROMO_SESSION_KEY, None)
        flash('The code is no longer valid.', 'error')
        return redirect(url_for('activate.activate_start'))

    matching_tests = Test.query.filter_by(
        category=flow['department'], level=flow['level']
    ).order_by(Test.id.asc()).all()

    if request.method == 'POST':
        chosen_ids = request.form.getlist('test_ids')
        chosen_ids = [int(i) for i in chosen_ids if i.isdigit()]
        valid_ids = {t.id for t in matching_tests}
        chosen_ids = [i for i in chosen_ids if i in valid_ids][:2]

        if len(chosen_ids) == 0:
            flash('Choose at least 1 test.', 'error')
            return render_template('activate/confirm.html', tests=matching_tests, flow=flow)

        now = datetime.utcnow()

        user = User.query.get(session['user_id'])
        if not user:
            return redirect(url_for('auth.index'))

        # Defense-in-depth: същата проверка за департамент, в случай на директен POST
        existing_dept = _user_active_department(user.id)
        if existing_dept and existing_dept != flow['department']:
            flash(
                f'You already have active Gold access for {existing_dept.capitalize()}. '
                f'One account can prepare for only one department at a time.',
                'error'
            )
            session.pop(PROMO_SESSION_KEY, None)
            return redirect(url_for('activate.activate_start'))

        # НЕ позволяваме Gold активацията да презаписва мълчаливо все още валиден Basic/Plus —
        # това би унищожило пълния им достъп в замяна на ограничения 2-тестов Gold достъп.
        blocked = paid_plan_block_message(user, now, promo) or code_already_used_message(user, promo) or code_unpaid_message(user, promo)
        if blocked:
            flash(blocked, 'error')
            return redirect(url_for('activate.activate_start', code=flow.get('code')))

        # Всяка активация на Gold код е напълно автономна — свой собствен
        # GoldGrant/PromoGrant (свои тестове, свой лимит, свой срок). НЕ се
        # слива с предишни активации. GoldGrant е ЗА Gold (10-пакет от
        # Stripe покупка), PromoGrant е ЗА Custom Promo (ръчно генериран
        # от admin) - ОТДЕЛНИ таблици (по изрично искане), не споделена
        # инфраструктура.
        from app.models.gold_grant import GoldGrant
        from app.models.promo_grant import PromoGrant
        from app.services.all_mistakes import apply_promo_flags
        from app.services.plans import gold_code_terms
        duration_days, quota = gold_code_terms(promo)
        new_expires = now + timedelta(days=duration_days)
        GrantModel = PromoGrant if promo.is_custom else GoldGrant
        grant = GrantModel(
            user_id=user.id,
            department=flow['department'],
            level=flow['level'],
            test_ids=json.dumps(chosen_ids),
            quota=quota,
            tests_used=0,
            activated_at=now,
            expires_at=new_expires,
            grace_until=new_expires + timedelta(days=promo_grace_days(promo)),
            promo_code=promo.code,
        )
        apply_promo_flags(grant, promo)
        db.session.add(grant)
        from app.utils.grant_cache import invalidate_cached_grants
        invalidate_cached_grants(user.id)

        # Легаси полета на User — пазим за обратна съвместимост с по-стари проверки
        # (напр. header badge), винаги отразяват НАЙ-КЪСНО изтичащия активен Gold grant.
        user.plan = 'gold'
        user.is_active = True
        if not user.plan_expires_at or new_expires > user.plan_expires_at:
            user.plan_expires_at = new_expires
            user.plan_grace_until = grant.grace_until
        user.plan_activated_at = user.plan_activated_at or now

        promo.is_used = True
        promo.used_by = user.email
        promo.used_at = now
        promo.department = flow['department']
        promo.level = flow['level']
        promo.selected_test_ids = json.dumps(chosen_ids)
        promo.activated_at = now

        db.session.commit()

        session.pop(PROMO_SESSION_KEY, None)
        flash(f'Gold code activated successfully! {duration_days} day{"s" if duration_days != 1 else ""} of full access.', 'success')
        return redirect(url_for('dashboard.user_dashboard'))

    return render_template('activate/confirm.html', tests=matching_tests, flow=flow)
