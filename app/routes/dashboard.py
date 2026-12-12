import os
import json
from flask import Blueprint, render_template, request, session, redirect, url_for, flash, jsonify
from app.extensions import db
from app.models.user import User
from app.services.reading_defaults import DEFAULT_THEME
from app.models.test import Test
from app.models.result import TestResult
from app.models.snapshot import MonthlySnapshot
from app.utils.decorators import admin_required, login_required, admin_required
from app.services.i18n import translate as _tr
from app.services.plans import promo_grace_days, promo_topics_allowed, custom_limit_reached
from datetime import datetime

dashboard = Blueprint("dashboard", __name__)


@dashboard.route('/api/history')
@login_required
def api_history():
    """API за History — първоначално зареждане (асинхронно, за бърз first paint) + load more пагинация"""
    from app.services.dashboard_stats import get_history_page
    user = User.query.get(session['user_id'])
    offset = request.args.get('offset', 0, type=int)
    limit = request.args.get('limit', 5, type=int)
    return jsonify(get_history_page(user, offset, limit))


@dashboard.route('/dashboard')
@login_required
def user_dashboard():
    from app.services.dashboard_stats import compute_dashboard_view_data
    user = User.query.get(session['user_id'])
    if user and user.is_admin:
        return redirect(url_for('admin.admin_dashboard'))
    data = compute_dashboard_view_data(user)
    if data['refreshed']:
        session['library_just_refreshed'] = True
    # Toast се показва само веднъж — при първото зареждане след refresh
    show_refresh_toast = session.pop('library_just_refreshed', False)
    del data['refreshed']
    data['library_refreshed'] = show_refresh_toast
    return render_template('user/dashboard.html', **data)

LEVEL_MAP = {
    'Operational Level': 'operational', 'operational level': 'operational',
    'operational': 'operational', 'Оперативно ниво': 'operational',
    'Management Level': 'management', 'management level': 'management',
    'management': 'management', 'Мениджърско ниво': 'management',
    'ETO': 'eto', 'eto': 'eto',
    'Master Level': 'master', 'master level': 'master',
    'master': 'master', 'Капитанско ниво': 'master',
    'Support Level': 'operational', 'support level': 'operational',
}


@dashboard.route('/conventions')
@login_required
def conventions():
    """Conventions - още в разработка: страница 'Under construction'."""
    user = User.query.get(session['user_id'])
    if user.is_admin:
        return redirect(url_for('admin.admin_dashboard'))
    return render_template('user/under_construction.html', user=user, page_title='Conventions')


@dashboard.route('/library')
@login_required
def library():
    from app.services.dashboard_stats import build_library_view_data
    from app.routes.activate import PROMO_SESSION_KEY
    user = User.query.get(session['user_id'])
    if user.is_admin:
        return redirect(url_for('admin.admin_dashboard'))

    gold_flow = session.get(PROMO_SESSION_KEY)
    gold_first_test_id = session.get('gold_first_test_id')
    gold_first_test_title = session.get('gold_first_test_title')

    tests_data, library_state, gold_activation, clear_gold_session = build_library_view_data(
        user, gold_flow, gold_first_test_id, gold_first_test_title)

    if clear_gold_session:
        session.pop(PROMO_SESSION_KEY, None)
        session.pop('gold_first_test_id', None)
        session.pop('gold_first_test_title', None)

    return render_template('user/library.html', tests=tests_data, library_state=library_state, user=user, gold_activation=gold_activation)

@dashboard.route('/library/select', methods=['POST'])
@login_required
def library_select():
    user = User.query.get(session['user_id'])
    if user.is_admin:
        return jsonify({'success': False, 'message': _tr('Invalid action.')}), 400

    test_id = request.json.get('test_id') if request.is_json else request.form.get('test_id')
    test = Test.query.get(test_id) if test_id else None
    if not test:
        return jsonify({'success': False, 'message': _tr('Invalid test.')}), 400

    # --- Gold код в процес на активиране ---
    # 1-ви клик: запазва избора в сесията и връща gold_prompt_second=True
    # (JS показва popup "избери още 1 - планът позволява 2", БЕЗ redirect).
    # 2-ри клик (различен тест): създава GoldGrant с ДВАТА теста, консумира
    # промо кода, чисти сесийното състояние - точно както преди правеше
    # activate/confirm.html, само вече през Library интерфейса.
    from app.routes.activate import PROMO_SESSION_KEY, _get_valid_promo
    from datetime import timedelta
    gold_flow = session.get(PROMO_SESSION_KEY)
    if gold_flow and gold_flow.get('code'):
        promo = _get_valid_promo(gold_flow['code'])
        if not promo:
            session.pop(PROMO_SESSION_KEY, None)
            session.pop('gold_first_test_id', None)
            session.pop('gold_first_test_title', None)
            return jsonify({'success': False, 'message': _tr('The code is no longer valid.')}), 400

        from app.routes.activate import paid_plan_block_message, code_already_used_message
        blocked = paid_plan_block_message(user, datetime.utcnow()) or code_already_used_message(user, promo)
        if blocked:
            return jsonify({'success': False, 'message': blocked}), 400

        first_test_id = session.get('gold_first_test_id')
        # Ограничение на департамент (ако admin го е задал при генериране на кода)
        if promo.department_restriction and (test.category or '').lower() != promo.department_restriction:
            return jsonify({'success': False, 'message': _tr('This code is valid only for {dept} tests.').format(dept=_tr(promo.department_restriction.capitalize()))}), 400

        topics_allowed = promo_topics_allowed(promo)

        # БЪГ ФИКС: преди тук ВИНАГИ се искаше 2-ри тест (gold_prompt_second),
        # независимо от topics_allowed - проверката за "само 1 департамент"
        # идваше чак СЛЕД избора на 2-ри тест и само ограничаваше категорията
        # му, вместо да спре искането за 2-ри тест изобщо. Сега: ако планът
        # позволява само 1 тема (topics_allowed<=1), 1-вият избор завършва
        # активацията директно, с САМО този тест.
        if not first_test_id and topics_allowed <= 1:
            first_test = test
            chosen_ids = [test.id]
        elif not first_test_id:
            # Планът позволява >1 тема - запомняме 1-вия избор, питаме за 2-ри.
            session['gold_first_test_id'] = test.id
            session['gold_first_test_title'] = test.title
            return jsonify({'success': True, 'gold_prompt_second': True, 'first_test_title': test.title})
        else:
            # Ограничение на теми/департаменти (topics_allowed) - ако е 1,
            # 2-рият избран тест трябва да е от СЪЩИЯ департамент като 1-вия
            # (тук вече не се стига при topics_allowed<=1 - горният клон я
            # хваща на 1-вия избор - но проверката остава като defensive
            # guard, ако някога промо междинно бъде понижен).
            first_test = Test.query.get(first_test_id)
            if topics_allowed <= 1 and first_test and (first_test.category or '').lower() != (test.category or '').lower():
                return jsonify({'success': False, 'message': _tr('This code allows tests from only 1 department — choose one from the same topic as the first test.')}), 400
            chosen_ids = [first_test_id, test.id] if test.id != first_test_id else [first_test_id]
        from app.models.gold_grant import GoldGrant
        from app.models.promo_grant import PromoGrant
        from app.services.all_mistakes import apply_promo_flags
        from app.services.plans import gold_code_terms
        now = datetime.utcnow()
        duration_days, quota = gold_code_terms(promo)
        new_expires = now + timedelta(days=duration_days)
        # GoldGrant е ЗА GOLD (10-пакет от Stripe покупка), PromoGrant е ЗА
        # PROMO (ръчно генериран Custom код от admin) - ОТДЕЛНИ таблици, по
        # изрично искане - Promo НЯМА нищо общо с Gold архитектурно, дори
        # да са били исторически споделяли инфраструктура.
        GrantModel = PromoGrant if promo.is_custom else GoldGrant
        grant = GrantModel(
            user_id=user.id, department=(first_test.category or test.category or 'deck').lower(),
            level=test.level, test_ids=json.dumps(chosen_ids),
            quota=quota, tests_used=0,
            activated_at=now, expires_at=new_expires,
            grace_until=new_expires + timedelta(days=promo_grace_days(promo)),
            promo_code=promo.code,
        )
        apply_promo_flags(grant, promo)
        db.session.add(grant)
        from app.utils.grant_cache import invalidate_cached_grants
        invalidate_cached_grants(user.id)

        user.plan = 'gold'
        user.is_active = True
        if not user.plan_expires_at or new_expires > user.plan_expires_at:
            user.plan_expires_at = new_expires
            user.plan_grace_until = grant.grace_until
        user.plan_activated_at = user.plan_activated_at or now

        # Usage tracking - зависи от usage_limit_type, не просто is_used=True
        # завинаги (иначе 'custom'/'multiple' кодове биха се блокирали след
        # първата активация от когото и да е).
        promo.used_count = (promo.used_count or 0) + 1
        limit_type = promo.usage_limit_type or 'single'
        if limit_type == 'single' or (limit_type == 'custom' and custom_limit_reached(promo, promo.used_count)):
            promo.is_used = True
        promo.used_by = user.email
        promo.used_at = now
        promo.department = grant.department
        promo.level = test.level
        promo.selected_test_ids = json.dumps(chosen_ids)
        promo.activated_at = now

        session.pop(PROMO_SESSION_KEY, None)
        session.pop('gold_first_test_id', None)
        session.pop('gold_first_test_title', None)
        db.session.commit()
        return jsonify({'success': True, 'test_id': test.id, 'test_title': test.title})

    # Клиентът зарежда тест от библиотеката САМО за Basic/Plus grant, който още
    # няма зареден тест (най-новоактивираният първи - току-що платеният план).
    # Веднъж зареден, тестът е фиксиран: преизбиране няма, нов тест = нов
    # платен план. Библиотеката за платен потребител иначе е само информативна.
    from app.models.plan_grant import PlanGrant
    now = datetime.utcnow()
    candidate_grants = (PlanGrant.query
                        .filter(PlanGrant.user_id == user.id, PlanGrant.expires_at > now)
                        .order_by(PlanGrant.activated_at.desc())
                        .all())
    waiting_grant = next((g for g in candidate_grants if g.library_test_id is None), None)
    # A Gold/Custom code that is active but has no test yet gets the picked test (its card on the dashboard is the empty one).
    from app.utils.grants import waiting_code_grants
    code_grant = None if waiting_grant else next(iter(waiting_code_grants(user.id, now)), None)
    if code_grant:
        from app.models.promo import PromoCode
        promo = PromoCode.query.filter_by(code=code_grant.promo_code).first() if code_grant.promo_code else None
        if promo and promo.department_restriction and (test.category or '').lower() != promo.department_restriction:
            return jsonify({'success': False, 'message': _tr('This code is valid only for {dept} tests.').format(dept=_tr(promo.department_restriction.capitalize()))}), 400
        code_grant.test_ids = json.dumps([test.id])
        code_grant.department = (test.category or code_grant.department or 'deck').lower()
        code_grant.level = test.level
        db.session.commit()
        from app.utils.grant_cache import invalidate_cached_grants
        invalidate_cached_grants(user.id)
        return jsonify({'success': True, 'test_id': test.id, 'test_title': test.title})
    if not waiting_grant and user.has_active_plan():
        return jsonify({'success': False,
                        'message': 'Your plan already has a loaded test. To work on another test, purchase a new plan.'}), 400
    if waiting_grant:
        waiting_grant.library_test_id = test.id
        waiting_grant.library_selected_at = datetime.utcnow()
        db.session.commit()
        # БЪГ ФИКС: липсваше invalidate на 15-сек grant_cache (виж
        # app/utils/grant_cache.py) - dashboard-ът четеше от кеша, който
        # продължаваше да връща СТАРИЯ (без избран тест) grant запис до
        # 15 секунди, дори след успешен избор. Потребител, избрал тест
        # веднага след покупка/redirect към dashboard, виждаше плана си
        # без прикачения тест - изглеждаше сякаш изборът не е сработил.
        from app.utils.grant_cache import invalidate_cached_grants
        invalidate_cached_grants(user.id)
        return jsonify({'success': True, 'test_id': test.id, 'test_title': test.title})

    # Free поток (легаси единично поле) - преизбирането вече е ВИНАГИ
    # позволено, като при Basic/Plus (same философия - клиентът може да си
    # смени избрания тест когато поиска, не само след като изтекат 7-те
    # дни). Всяко (пре)избиране рестартира свеж безплатен прозорец за НОВИЯ
    # тест. Преди тази промяна тук имаше блокиращо съобщение "вече имаш
    # избран тест за тази седмица", което не позволяваше смяна на темата.
    user.library_test_id = test.id
    user.library_selected_at = datetime.utcnow()
    user.library_last_simulator_at = None

    # Запис в историята (FreeSession) - за да се вижда Free план в
    # Usage/Billing попъпа на админа, точно както Basic/Plus/Gold.
    from app.models.free_session import FreeSession
    window_days = user.LIBRARY_WINDOW_DAYS
    from datetime import timedelta
    session_row = FreeSession(
        user_id=user.id, test_id=test.id,
        activated_at=user.library_selected_at,
        expires_at=user.library_selected_at + timedelta(days=window_days),
    )
    db.session.add(session_row)
    db.session.commit()

    return jsonify({'success': True, 'test_id': test.id, 'test_title': test.title})


@dashboard.route('/library/gold-finish', methods=['POST'])
@login_required
def library_gold_finish():
    """Завършва Gold активацията само с 1-я избран тест (потребителят не иска
    да добавя втори, макар планът да позволява до 2)."""
    user = User.query.get(session['user_id'])
    from app.routes.activate import PROMO_SESSION_KEY, _get_valid_promo
    from datetime import timedelta
    gold_flow = session.get(PROMO_SESSION_KEY)
    first_test_id = session.get('gold_first_test_id')
    if not gold_flow or not first_test_id:
        return jsonify({'success': False, 'message': 'There is no active Gold selection.'}), 400
    promo = _get_valid_promo(gold_flow.get('code'))
    if not promo:
        session.pop(PROMO_SESSION_KEY, None)
        session.pop('gold_first_test_id', None)
        session.pop('gold_first_test_title', None)
        return jsonify({'success': False, 'message': _tr('The code is no longer valid.')}), 400

    test = Test.query.get(first_test_id)
    if not test:
        return jsonify({'success': False, 'message': _tr('Invalid test.')}), 400

    from app.routes.activate import paid_plan_block_message, code_already_used_message
    blocked = paid_plan_block_message(user, datetime.utcnow()) or code_already_used_message(user, promo)
    if blocked:
        return jsonify({'success': False, 'message': blocked}), 400

    from app.models.gold_grant import GoldGrant
    from app.models.promo_grant import PromoGrant
    from app.services.all_mistakes import apply_promo_flags
    from app.services.plans import gold_code_terms
    now = datetime.utcnow()
    duration_days, quota = gold_code_terms(promo)
    new_expires = now + timedelta(days=duration_days)
    GrantModel = PromoGrant if promo.is_custom else GoldGrant
    grant = GrantModel(
        user_id=user.id, department=(test.category or 'deck').lower(),
        level=test.level, test_ids=json.dumps([test.id]),
        quota=quota, tests_used=0,
        activated_at=now, expires_at=new_expires,
        grace_until=new_expires + timedelta(days=promo_grace_days(promo)),
        promo_code=promo.code,
    )
    apply_promo_flags(grant, promo)
    db.session.add(grant)
    from app.utils.grant_cache import invalidate_cached_grants
    invalidate_cached_grants(user.id)

    user.plan = 'gold'
    user.is_active = True
    if not user.plan_expires_at or new_expires > user.plan_expires_at:
        user.plan_expires_at = new_expires
        user.plan_grace_until = grant.grace_until
    user.plan_activated_at = user.plan_activated_at or now

    promo.used_count = (promo.used_count or 0) + 1
    limit_type = promo.usage_limit_type or 'single'
    if limit_type == 'single' or (limit_type == 'custom' and custom_limit_reached(promo, promo.used_count)):
        promo.is_used = True
    promo.used_by = user.email
    promo.used_at = now
    promo.department = grant.department
    promo.level = test.level
    promo.selected_test_ids = json.dumps([test.id])
    promo.activated_at = now

    session.pop(PROMO_SESSION_KEY, None)
    session.pop('gold_first_test_id', None)
    session.pop('gold_first_test_title', None)
    db.session.commit()
    return jsonify({'success': True})


@dashboard.route('/history')
@login_required
def history():
    user = User.query.get(session['user_id'])
    if user and user.is_admin:
        return redirect(url_for('admin.admin_dashboard'))

    # Същата 30-дневна grace логика, ползвана вече от dashboard джаджата
    # (/api/history) - резултат от изтекъл grant остава видим ОЩЕ 30 дни
    # след expires_at, не изчезва веднага. Преди тази промяна пълната
    # /history страница нямаше никакво филтриране (показваше всичко
    # завинаги) - несъответствие с dashboard джаджата, сега уеднаквено.
    from app.utils.grants import find_result_grant, result_visible, auto_delete_expired_results
    auto_delete_expired_results()

    now = datetime.utcnow()
    from app.utils.grant_cache import fetch_all_grants
    _all_gold, _all_promo, _all_plan = fetch_all_grants(user.id)
    gold_c = {user.id: _all_gold}
    promo_c = {user.id: _all_promo}
    plan_c = {user.id: _all_plan}
    free_c = {}

    all_results = TestResult.query.filter_by(user_id=user.id).order_by(TestResult.taken_at.desc()).all()
    results = []
    for r in all_results:
        status, grant = find_result_grant(r, now, gold_c, plan_c, promo_c, free_c)
        if result_visible(r, status, grant, now):
            results.append(r)

    from app.services.review_access import review_locked
    return render_template('user/history.html', user=user, results=results, review_locked=review_locked(user))

# ============================================================
#  TEST-TAKING ROUTES (Test/Mix/Mistakes/Simulator/Demo/Images) → app/routes/test_taking.py
# ============================================================

# ============================================================
#  SUPPORT CENTER ROUTES → app/routes/support.py
# ============================================================

# ============================================================
#  ADMIN ROUTES
# ============================================================


# User API routes (preferences, usage, billing, ads) → app/routes/user_settings.py


# Admin routes → app/routes/admin.py


@dashboard.route('/library/search')
@login_required
def library_search():
    from flask import jsonify
    from app.services.dashboard_stats import search_library_tests
    q = request.args.get('q', '').strip()
    return jsonify(search_library_tests(q))


# ── support routes ──


@dashboard.route('/api/test-preferences', methods=['GET', 'POST'])
@login_required
def api_test_preferences():
    """
    Настройки за четене на тестовете (font size/theme/family) - от
    менюто с 3-те чертички в хедъра на всеки тест/симулатор. Отделни
    слайдери (0-10) и шрифтове за ВЪПРОСА и за ОТГОВОРИТЕ поотделно.
    Записват се веднъж в акаунта, важат за ВСИЧКИ функции за решаване на
    тестове.
    """
    user = User.query.get(session['user_id'])
    if request.method == 'GET':
        return jsonify({
            'q_font_size': user.pref_q_font_size if user.pref_q_font_size is not None else 5,
            'a_font_size': user.pref_a_font_size if user.pref_a_font_size is not None else 5,
            'highlight_intensity': user.pref_highlight_intensity if user.pref_highlight_intensity is not None else 5,
            'theme': user.pref_theme or DEFAULT_THEME,
            'bg_brightness': user.pref_bg_brightness if user.pref_bg_brightness is not None else 5,
            'font_weight': user.pref_font_weight if user.pref_font_weight is not None else 5,
            'image_size': user.pref_image_size if user.pref_image_size is not None else 5,
            'q_font_family': user.pref_q_font_family or 'default',
            'a_font_family': user.pref_a_font_family or 'default',
            'q_bold': user.pref_q_bold if user.pref_q_bold is not None else True,
            'a_bold': user.pref_a_bold if user.pref_a_bold is not None else False,
        })

    data = request.get_json(silent=True) or {}

    # Бутонът 'Reset to Default' в менюто - връща ВСИЧКИ настройки на
    # стойностите по подразбиране. Стойностите по подразбиране могат да
    # се сменят по-късно от потребителя (засега: средата на всеки слайдер,
    # светла тема, стандартен шрифт, удебелен въпрос/неудебелени отговори).
    if data.get('reset'):
        user.pref_q_font_size = 5
        user.pref_a_font_size = 5
        user.pref_highlight_intensity = 5
        user.pref_theme = DEFAULT_THEME
        user.pref_bg_brightness = 5
        user.pref_font_weight = 5
        user.pref_image_size = 5
        user.pref_q_font_family = 'default'
        user.pref_a_font_family = 'default'
        user.pref_q_bold = True
        user.pref_a_bold = False
        db.session.commit()
        return jsonify({'success': True, 'reset': True})

    if 'q_font_size' in data:
        try:
            v = int(data['q_font_size'])
            if 0 <= v <= 10:
                user.pref_q_font_size = v
        except (TypeError, ValueError):
            pass
    if 'a_font_size' in data:
        try:
            v = int(data['a_font_size'])
            if 0 <= v <= 10:
                user.pref_a_font_size = v
        except (TypeError, ValueError):
            pass
    for key, attr in (('highlight_intensity', 'pref_highlight_intensity'),
                      ('bg_brightness', 'pref_bg_brightness'),
                      ('font_weight', 'pref_font_weight'),
                      ('image_size', 'pref_image_size')):
        if key in data:
            try:
                v = int(data[key])
                if 0 <= v <= 10:
                    setattr(user, attr, v)
            except (TypeError, ValueError):
                pass
    if 'theme' in data and data['theme'] in ('dark', 'light', 'sepia', 'ink'):
        user.pref_theme = data['theme']
    if 'q_font_family' in data and data['q_font_family'] in ('default', 'georgia', 'times', 'verdana', 'arial', 'roboto', 'opensans', 'montserrat', 'poppins', 'lato', 'nunito', 'worksans', 'raleway', 'sourcesans', 'notosans', 'merriweather', 'playfair', 'ptserif', 'oswald', 'rubik', 'ubuntu'):
        user.pref_q_font_family = data['q_font_family']
    if 'a_font_family' in data and data['a_font_family'] in ('default', 'georgia', 'times', 'verdana', 'arial', 'roboto', 'opensans', 'montserrat', 'poppins', 'lato', 'nunito', 'worksans', 'raleway', 'sourcesans', 'notosans', 'merriweather', 'playfair', 'ptserif', 'oswald', 'rubik', 'ubuntu'):
        user.pref_a_font_family = data['a_font_family']
    if 'q_bold' in data:
        user.pref_q_bold = bool(data['q_bold'])
    if 'a_bold' in data:
        user.pref_a_bold = bool(data['a_bold'])
    db.session.commit()
    return jsonify({'success': True})

@dashboard.route('/api/random-ad')
def api_random_ad():
    from app.models.ad import Ad
    ad = Ad.query.filter_by(is_active=True).order_by(db.func.random()).first()
    if not ad:
        return jsonify({'ad': None})
    ad.impressions = (ad.impressions or 0) + 1
    db.session.commit()
    return jsonify({'ad': {
        'id': ad.id, 'title': ad.title, 'image_url': ad.image_url or '',
        'link_url': ad.link_url or '', 'body': ad.body or '',
    }})


@dashboard.route('/api/ad-click/<int:ad_id>', methods=['POST'])
def api_ad_click(ad_id):
    from app.models.ad import Ad
    ad = Ad.query.get(ad_id)
    if ad:
        ad.clicks = (ad.clicks or 0) + 1
        db.session.commit()
    return jsonify({'success': True})


@dashboard.route('/api/my-usage')
@login_required
def api_my_usage():
    from app.services.usage import build_usage_cards
    user = User.query.get(session['user_id'])
    return jsonify({'cards': build_usage_cards(user)})


@dashboard.route('/api/my-billing')
@login_required
def api_my_billing():
    from app.services.usage import build_billing_data
    user = User.query.get(session['user_id'])
    payments, activated_codes = build_billing_data(user)
    return jsonify({'payments': payments, 'activated_codes': activated_codes})


