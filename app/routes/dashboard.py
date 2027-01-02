import os
import json
from flask import Blueprint, render_template, request, session, redirect, url_for, flash, jsonify
from app.extensions import db
from app.models.user import User
from app.services.reading_defaults import (DEFAULT_THEME, SELECTABLE_THEMES, selectable_theme,
                                           TEST_LAYOUTS, DEFAULT_MISTAKES_ORDER, DEFAULT_TEST_ORDER, QUESTION_ORDERS, DEFAULT_TEST_LAYOUT, DEFAULT_REVEAL_ANSWERS)
from app.models.test import Test
from app.models.result import TestResult
from app.models.snapshot import MonthlySnapshot
from app.utils.decorators import admin_required, login_required, admin_required
from app.services.i18n import translate as _tr
from app.services.plans import promo_grace_days, promo_topics_allowed, custom_limit_reached
from app.services.desktop_scope import is_program, scope_for_request
from app.services.test_progress import started_buttons, unfinished
from app.utils.fresh import fresh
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
    return jsonify(get_history_page(user, offset, limit, scope_for_request(user)))


@dashboard.route('/dashboard')
@login_required
def user_dashboard():
    from app.services.dashboard_stats import compute_dashboard_view_data, get_history_page, needs_test_selection
    user = User.query.get(session['user_id'])
    if user and user.is_admin:
        return redirect(url_for('admin.admin_dashboard'))
    data = compute_dashboard_view_data(user, scope_for_request(user))
    if data['refreshed']:
        session['library_just_refreshed'] = True
    # Entering the app straight on /dashboard (bookmark, typed address: the browser says Sec-Fetch-Site: none) with
    # no test chosen -> Library. Links inside the app and addresses with parameters (popups, news) stay here.
    # The window of the Windows program always says "none", so it names a click inside the app itself (X-Maradtest-Nav).
    if request.headers.get('Sec-Fetch-Site') == 'none' and request.headers.get('X-Maradtest-Nav') != 'inside' and not request.args and needs_test_selection(user):
        return redirect(url_for('dashboard.library'))
    # Toast се показва само веднъж — при първото зареждане след refresh
    show_refresh_toast = session.pop('library_just_refreshed', False)
    del data['refreshed']
    data['library_refreshed'] = show_refresh_toast
    left = unfinished(user)
    data['started'] = started_buttons(left)
    data['unfinished_rows'] = [p for p in left if p['type'] == 'mistakes']          # no button of their own
    data['first_results'] = get_history_page(user, 0, 1, scope_for_request(user)) if data['total_tests'] and not is_program() else None
    return fresh(render_template('user/dashboard.html', **data))

HISTORY_ROWS = 20          # one load of History (data-limit in templates/user/history.html)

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

    if session.get('desktop_device'):
        from app.services.desktop_site import library_for_program
        tests_data, library_state = library_for_program(user, tests_data, library_state)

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
        from app.services.promo_activation import flow_promo, open_code_grant, fill_code_grant
        promo = flow_promo(user.id, gold_flow['code'])
        if not promo:
            session.pop(PROMO_SESSION_KEY, None)
            session.pop('gold_first_test_id', None)
            session.pop('gold_first_test_title', None)
            return jsonify({'success': False, 'message': _tr('The code is no longer valid.')}), 400

        if not open_code_grant(user.id, promo):      # a flow that was not started at the entry (old session): the entry rules apply here
            from app.routes.activate import paid_plan_block_message, code_already_used_message, code_unpaid_message
            blocked = paid_plan_block_message(user, datetime.utcnow(), promo) or code_already_used_message(user, promo) or code_unpaid_message(user, promo)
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
            first_grant = fill_code_grant(user, promo, [test.id], (test.category or 'deck').lower(), test.level)   # the first test is kept even if the page is closed now
            db.session.commit()
            from app.utils.grants import code_picks_left
            return jsonify({'success': True, 'gold_prompt_second': True, 'first_test_title': test.title, 'picks_left': code_picks_left(first_grant)})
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
        fill_code_grant(user, promo, chosen_ids, (first_test.category or test.category or 'deck').lower(), test.level)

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
    waiting_grant = next((g for g in candidate_grants if not g.by_department and g.library_test_id is None), None)
    # A Gold/Custom code that is active but has no test yet gets the picked test (its card on the dashboard is the empty one).
    from app.utils.grants import waiting_code_grants
    code_grant = None if waiting_grant else next(iter(waiting_code_grants(user.id, now)), None)
    if code_grant:
        from app.models.promo import PromoCode
        promo = PromoCode.query.filter_by(code=code_grant.promo_code).first() if code_grant.promo_code else None
        if promo and promo.department_restriction and (test.category or '').lower() != promo.department_restriction:
            return jsonify({'success': False, 'message': _tr('This code is valid only for {dept} tests.').format(dept=_tr(promo.department_restriction.capitalize()))}), 400
        already = code_grant.test_id_list()
        if test.id in already:
            return jsonify({'success': False, 'message': _tr('This test is already loaded to the code.')}), 400
        code_grant.test_ids = json.dumps(already + [test.id])       # the next test of the code joins the ones already chosen
        code_grant.department = code_grant.department or (test.category or 'deck').lower()
        code_grant.level = code_grant.level or test.level
        db.session.commit()
        from app.utils.grant_cache import invalidate_cached_grants
        invalidate_cached_grants(user.id)
        return jsonify({'success': True, 'test_id': test.id, 'test_title': test.title})
    # A plan that opens a department (services/department_access.py): the first test decides which one, so the browser asks before it.
    from app.services import department_access as doors
    door = None if waiting_grant else doors.door_for(user, test.id) or doors.waiting_door(user)
    if door:
        if not door.department and not request.json.get('confirm_department'):
            return jsonify({'success': False, 'confirm_department': doors.department_of(test.category)}), 409
        doors.choose(door, test)
        db.session.commit()
        return jsonify({'success': True, 'test_id': test.id, 'test_title': test.title})
    if not waiting_grant and doors.refuses(user, test.id):
        return jsonify({'success': False, 'message': _tr('This department is closed on your plan.')}), 403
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


@dashboard.route('/library/close', methods=['POST'])
@login_required
def library_close():
    """Takes a test out of Home and All Mistakes; everything about it is kept."""
    from app.services.department_access import close
    user = User.query.get(session['user_id'])
    changed = close(user, (request.get_json(silent=True) or {}).get('test_id'))
    db.session.commit()
    return jsonify({'success': changed}), 200 if changed else 404


@dashboard.route('/library/gold-finish', methods=['POST'])
@login_required
def library_gold_finish():
    """Завършва Gold активацията само с 1-я избран тест (потребителят не иска
    да добавя втори, макар планът да позволява до 2)."""
    user = User.query.get(session['user_id'])
    from app.routes.activate import PROMO_SESSION_KEY
    from app.services.promo_activation import flow_promo, open_code_grant, fill_code_grant
    gold_flow = session.get(PROMO_SESSION_KEY)
    first_test_id = session.get('gold_first_test_id')
    if not gold_flow or not first_test_id:
        return jsonify({'success': False, 'message': 'There is no active Gold selection.'}), 400
    promo = flow_promo(user.id, gold_flow.get('code'))
    if not promo:
        session.pop(PROMO_SESSION_KEY, None)
        session.pop('gold_first_test_id', None)
        session.pop('gold_first_test_title', None)
        return jsonify({'success': False, 'message': _tr('The code is no longer valid.')}), 400

    test = Test.query.get(first_test_id)
    if not test:
        return jsonify({'success': False, 'message': _tr('Invalid test.')}), 400

    if not open_code_grant(user.id, promo):      # a flow that was not started at the entry (old session): the entry rules apply here
        from app.routes.activate import paid_plan_block_message, code_already_used_message, code_unpaid_message
        blocked = paid_plan_block_message(user, datetime.utcnow(), promo) or code_already_used_message(user, promo) or code_unpaid_message(user, promo)
        if blocked:
            return jsonify({'success': False, 'message': blocked}), 400

    fill_code_grant(user, promo, [test.id], (test.category or 'deck').lower(), test.level)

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
    from app.utils.grants import find_result_grant, has_running_plan, result_visible, auto_delete_expired_results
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
    running = has_running_plan(user.id, now, gold_c, promo_c, plan_c)          # with a plan nothing leaves the history
    scope = scope_for_request(user)
    for r in all_results:
        status, grant = find_result_grant(r, now, gold_c, plan_c, promo_c, free_c)
        if (running or result_visible(r, status, grant, now)) and (not scope or scope.shows_result(r)):
            results.append(r)

    from app.services.review_access import review_locked
    # nothing solved yet: with a loaded test (same cards as the dashboard) the page only says so, without one it leads to the Library
    from app.services.dashboard_stats import compute_dashboard_view_data, get_history_page
    has_test = not results and bool(compute_dashboard_view_data(user, scope)['all_cards'])
    first_results = get_history_page(user, 0, HISTORY_ROWS, scope) if results and not is_program() else None          # with the page, so nothing is replaced in it later
    return render_template('user/history.html', user=user, results=results, has_test=has_test, review_locked=review_locked(user), first_results=first_results)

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
    found = search_library_tests(q)
    if session.get('desktop_device'):          # the program: only the names
        found = [{**t, 'question_count': None} for t in found]
    return jsonify(found)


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
            'theme': selectable_theme(user.pref_theme),
            'bg_brightness': user.pref_bg_brightness if user.pref_bg_brightness is not None else 5,
            'font_weight': user.pref_font_weight if user.pref_font_weight is not None else 5,
            'image_size': user.pref_image_size if user.pref_image_size is not None else 5,
            'q_font_family': user.pref_q_font_family or 'default',
            'a_font_family': user.pref_a_font_family or 'default',
            'q_bold': user.pref_q_bold if user.pref_q_bold is not None else True,
            'a_bold': user.pref_a_bold if user.pref_a_bold is not None else False,
            'test_layout': user.pref_test_layout if user.pref_test_layout in TEST_LAYOUTS else DEFAULT_TEST_LAYOUT,
            'reveal_answers': user.pref_reveal_answers if user.pref_reveal_answers is not None else DEFAULT_REVEAL_ANSWERS,
            'mistakes_order': user.pref_mistakes_order or DEFAULT_MISTAKES_ORDER,
            'test_order': user.pref_test_order or DEFAULT_TEST_ORDER,
        })

    data = request.get_json(silent=True) or {}

    # Бутонът 'Reset all settings' в менюто - връща ВСИЧКИ настройки на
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
        user.pref_test_layout = DEFAULT_TEST_LAYOUT
        user.pref_reveal_answers = DEFAULT_REVEAL_ANSWERS
        user.pref_mistakes_order = DEFAULT_MISTAKES_ORDER
        user.pref_test_order = DEFAULT_TEST_ORDER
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
    if data.get('theme') == 'sepia':
        data['theme'] = 'white'                     # the sepia theme was replaced by the white one (a page opened before the update)
    if 'theme' in data and data['theme'] in SELECTABLE_THEMES:     # dark and ink are no longer offered
        user.pref_theme = data['theme']
    if 'q_font_family' in data and data['q_font_family'] in ('default', 'georgia', 'times', 'verdana', 'arial', 'roboto', 'opensans', 'montserrat', 'poppins', 'lato', 'nunito', 'worksans', 'raleway', 'sourcesans', 'notosans', 'merriweather', 'playfair', 'ptserif', 'oswald', 'rubik', 'ubuntu'):
        user.pref_q_font_family = data['q_font_family']
    if 'a_font_family' in data and data['a_font_family'] in ('default', 'georgia', 'times', 'verdana', 'arial', 'roboto', 'opensans', 'montserrat', 'poppins', 'lato', 'nunito', 'worksans', 'raleway', 'sourcesans', 'notosans', 'merriweather', 'playfair', 'ptserif', 'oswald', 'rubik', 'ubuntu'):
        user.pref_a_font_family = data['a_font_family']
    if 'q_bold' in data:
        user.pref_q_bold = bool(data['q_bold'])
    if 'a_bold' in data:
        user.pref_a_bold = bool(data['a_bold'])
    if data.get('test_layout') in TEST_LAYOUTS:
        user.pref_test_layout = data['test_layout']
    if 'reveal_answers' in data:
        user.pref_reveal_answers = bool(data['reveal_answers'])
    if data.get('mistakes_order') in QUESTION_ORDERS:
        user.pref_mistakes_order = data['mistakes_order']
    if data.get('test_order') in QUESTION_ORDERS:
        user.pref_test_order = data['test_order']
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


