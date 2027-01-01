"""
app/services/dashboard_stats.py
Business логика за user dashboard изгледа — извлечена от
app/routes/dashboard.py::user_dashboard (Правило 4: CLAUDE.md).

compute_dashboard_view_data() връща template context за
render_template('user/dashboard.html'). Таблото се показва винаги - изборът на
тест в Library не е задължителен. needs_test_selection() казва само дали
потребителят да бъде заведен в Library при влизане.
"""
import math
from datetime import datetime
from flask import current_app
from app.extensions import db
from app.models.test import Test
from app.services.readiness import scale_of
from app.services.test_split import SPLIT_RANGE, of_tests
from app.services.results import PASS_PERCENT
from app.models.result import TestResult
from app.services.all_mistakes import quota_used
from app.services.plans import simulator_label
from app.utils.codes import get_or_create_subscription_code, free_code
from app.utils.grants import code_picks_left, grant_test_usage
from app.services.department_access import (active_doors, covered_ids, department_of, home_card, is_door, library_door, quota_of,
                                            shown_ids)


def needs_test_selection(user):
    """True when the user, on entering the app, should be taken to the Library to choose a test:
    - active Basic/Plus plan(s) where none of them has a chosen test yet, or
    - no test chosen by any plan / code and no active free test.
    The old is_active flag is not looked at: it stays True after the access has expired.
    Never used to block in-app navigation to the dashboard."""
    plan_grants = user.active_plan_grants()
    if plan_grants and not any(shown_ids(g) for g in plan_grants):
        return True
    if any(shown_ids(g) for g in plan_grants + user.active_gold_grants() + user.active_promo_grants()):
        return False
    return not user.library_window_active()


def compute_dashboard_view_data(user, scope=None):
    """scope: only in the Windows program (services/desktop_scope.py) - the plans, codes and results it may show."""
    from app.models.gold_grant import GoldGrant
    from app.models.promo_grant import PromoGrant
    from app.models.plan_grant import PlanGrant
    from app.utils.grant_cache import fetch_all_grants
    from app.utils.grants import grant_plan_label

    total_tests = TestResult.query.filter_by(user_id=user.id).count()

    _all_gold_grants, _all_promo_grants, _all_plan_grants = fetch_all_grants(user.id)
    _now = datetime.utcnow()
    user._cached_gold_grants = [g for g in _all_gold_grants if g.expires_at > _now]
    user._cached_promo_grants = [g for g in _all_promo_grants if g.expires_at > _now]
    user._cached_plan_grants = [g for g in _all_plan_grants if g.expires_at > _now]

    if scope:
        _all_gold_grants, _all_promo_grants, _all_plan_grants = ([g for g in kind if scope.accepts(g)] for kind in (_all_gold_grants, _all_promo_grants, _all_plan_grants))
        total_tests = sum(1 for r in TestResult.query.filter_by(user_id=user.id).all() if scope.shows_result(r))

    results = []
    result_code_by_id = {}

    needed_test_ids = set()
    if user.library_test_id:
        needed_test_ids.add(user.library_test_id)
    for g in _all_gold_grants + _all_promo_grants + _all_plan_grants:
        if g.expires_at > _now:
            needed_test_ids.update(shown_ids(g))

    all_tests = (Test.query
                 .options(db.defer(Test.questions_json))
                 .filter(Test.id.in_(needed_test_ids)).all()
                 if needed_test_ids else [])

    refreshed = user.library_refresh_if_expired()
    if refreshed:
        db.session.commit()

    now = datetime.utcnow()
    plan_days_left = user.effective_days_left()

    library_state = {
        'is_premium': user.has_active_plan(),
        'selected_test_id': user.library_test_id,
        'days_left': user.library_days_left(),
        'window_active': user.library_window_active(),
        'simulator_available_today': user.library_simulator_available() and user.library_quota_remaining() > 0,
    }

    # the plans that open a department have one card of their own kind (home_card); below are the older purchases and the Custom codes
    doors = [g for g in active_doors(user) if not scope or scope.accepts(g)]
    _all_gold_grants, _all_plan_grants = [g for g in _all_gold_grants if not is_door(g)], [g for g in _all_plan_grants if not is_door(g)]
    active_plan_grants_qs = sorted([g for g in _all_plan_grants if g.expires_at > _now], key=lambda g: g.activated_at)
    # Choosing a test is optional: only ENTERING the app (login, "/", opening /dashboard directly) sends the user
    # to the Library (needs_test_selection); moving to Home inside the app never does.
    has_active_gold = any(g.expires_at > _now for g in _all_gold_grants) or any(g.expires_at > _now for g in _all_promo_grants)

    if scope:          # the Free plan is not for the program
        tests = []
    elif user.library_window_active() and user.library_test_id:
        tests = [t for t in all_tests if t.id == user.library_test_id]
    elif user.is_active and user.library_test_id:
        tests = [t for t in all_tests if t.id == user.library_test_id]
    else:
        tests = []

    gold_cards = []
    empty_cards = []      # paid plan / code with no test chosen yet: an empty card on the dashboard asks for one
    test_grant_info = {}
    # БЪГ ФИКС: преди тук беше 'if user.plan == 'gold':' - остаряло legacy
    # поле, което activate_plan() ПРЕЗАПИСВА при всяка нова Basic/Plus
    # активация (сочи към плана с НАЙ-КЪСНО изтичане, не 'дали има активен
    # Gold/Custom grant'). Потребител с активен Custom Promo grant, който
    # ПОСЛЕ активира Basic/Plus - user.plan вече е 'basic'/'plus', не
    # 'gold' - целият Gold/Custom card блок се пропускаше ИЗЦЯЛО на
    # dashboard-а, независимо че PromoGrant/GoldGrant записът е напълно
    # валиден и активен (виждан коректно в Billing/Usage, но не и тук).
    # has_active_gold вече е изчислена по-горе от РЕАЛНИТЕ активни
    # GoldGrant/PromoGrant записи.
    if has_active_gold:
        active_grants = sorted(
            [g for g in _all_gold_grants if g.expires_at > _now] + [g for g in _all_promo_grants if g.expires_at > _now],
            key=lambda g: g.activated_at
        )
        gold_tests_union = []
        gold_grant_codes = {}
        for g in active_grants:
            g_test_ids = g.test_id_list()
            g_tests = [t for t in all_tests if t.id in g_test_ids]
            g_days_left = max(0, math.ceil((g.expires_at - now).total_seconds() / 86400))
            if not g_test_ids:
                # Gold/Custom grant with no test yet: an empty card that asks for a test (not a card with no rows)
                g_code = g.promo_code or get_or_create_subscription_code('gold', g.id)
                gold_grant_codes[g.id] = g_code
                empty_cards.append(_empty_card(g, grant_plan_label(g), g_code, g_days_left, now))
                continue
            # Every test of the code has its own counter (the code's quota is the limit of each test); the card sums them for the totals.
            per_test_used = grant_test_usage(g, user.id, [t.id for t in g_tests])
            per_test = {tid: {'remaining': max(0, g.quota - used), 'quota': g.quota} for tid, used in per_test_used.items()}
            g_quota_total = g.quota * max(1, len(g_tests))
            g_remaining = sum(v['remaining'] for v in per_test.values()) if per_test else g.quota
            g_plan_label = grant_plan_label(g)
            g_code = g.promo_code or get_or_create_subscription_code('gold', g.id)
            gold_grant_codes[g.id] = g_code
            picks_left = code_picks_left(g)
            if picks_left:       # the code allows more tests than were chosen: the empty card stays until they are all picked
                empty_cards.append(_empty_card(g, g_plan_label, g_code, g_days_left, now, picks_left))
            gold_cards.append({
                'grant': g, 'tests': g_tests, 'days_left': g_days_left,
                'tests_remaining': g_remaining, 'tests_quota': g_quota_total,
                'per_test': per_test if len(g_tests) > 1 else None,      # several tests under one code: a counter on every test row
                'department': g.department, 'plan_label': g_plan_label,
                'subscription_code': g_code,
            })
            for t in g_tests:
                test_grant_info[t.id] = {
                    'days_left': g_days_left, 'tests_remaining': per_test[t.id]['remaining'],
                    'tests_quota': g.quota, 'grant_id': g.id, 'activated_at': g.activated_at,
                    'subscription_code': g_code,
                }
            gold_tests_union.extend(g_tests)

        if active_grants:
            tests = gold_tests_union
    else:
        gold_grant_codes = {}

    plan_cards = []
    plan_tests_union = []
    plan_grant_codes = {}
    for g in active_plan_grants_qs:
        g_code = get_or_create_subscription_code('plan', g.id)
        plan_grant_codes[g.id] = g_code
        if not g.library_test_id:
            empty_cards.append(_empty_card(g, g.plan.capitalize(), g_code, max(0, math.ceil((g.expires_at - now).total_seconds() / 86400)), now))
            continue
        g_test = next((t for t in all_tests if t.id == g.library_test_id), None)
        if not g_test:
            continue
        g_days_left = max(0, math.ceil((g.expires_at - now).total_seconds() / 86400))
        g_used_real = quota_used(user.id, [g.library_test_id], g.activated_at)
        g_remaining = max(0, g.quota - g_used_real)
        plan_cards.append({
            'grant': g, 'tests': [g_test], 'days_left': g_days_left,
            'tests_remaining': g_remaining, 'tests_quota': g.quota,
            'department': (g_test.category or '').lower(), 'plan_label': g.plan.capitalize(),
            'subscription_code': g_code,
        })
        test_grant_info[g_test.id] = {
            'days_left': g_days_left, 'tests_remaining': g_remaining,
            'tests_quota': g.quota, 'grant_id': g.id, 'activated_at': g.activated_at,
            'subscription_code': g_code,
        }
        plan_tests_union.append(g_test)

    for g in doors:
        is_gold = not hasattr(g, 'plan')
        g_code = (g.promo_code if is_gold else None) or get_or_create_subscription_code('gold' if is_gold else 'plan', g.id)
        (gold_grant_codes if is_gold else plan_grant_codes)[g.id] = g_code
        card = home_card(g, user.id, all_tests, grant_plan_label(g) if is_gold else g.plan.capitalize(), g_code, now)
        if not card['tests']:
            empty_cards.append(_empty_card(g, card['plan_label'], g_code, card['days_left'], now))
            continue
        plan_cards.append(card)
        for t in card['tests']:
            test_grant_info[t.id] = {'days_left': card['days_left'], 'tests_remaining': card['per_test'][t.id]['remaining'],
                                     'tests_quota': card['per_test'][t.id]['quota'], 'grant_id': g.id, 'activated_at': g.activated_at, 'subscription_code': g_code}
        plan_tests_union.extend(card['tests'])

    if plan_tests_union:
        tests = (tests or []) + [t for t in plan_tests_union if t not in tests]

    from app.services.plans import FREE_PLAN
    FREE_QUOTA = FREE_PLAN['tests_quota']
    free_cards = []
    if not scope and not gold_cards and not plan_cards and user.library_window_active() and user.library_test_id:
        free_test = next((t for t in all_tests if t.id == user.library_test_id), None)
        if free_test:
            free_days_left = user.library_days_left()
            free_used_real = quota_used(user.id, [free_test.id], (user.library_selected_at or now))
            free_remaining = max(0, FREE_QUOTA - free_used_real)
            free_cards.append({
                'grant': None, 'tests': [free_test], 'days_left': free_days_left,
                'tests_remaining': free_remaining, 'tests_quota': FREE_QUOTA,
                'department': (free_test.category or '').lower(), 'plan_label': 'Free',
                'subscription_code': f"BG{free_code(user.id)}",
                'sim_available': user.library_simulator_available() and free_remaining > 0,
            })
            test_grant_info[free_test.id] = {
                'days_left': free_days_left, 'tests_remaining': free_remaining,
                'tests_quota': FREE_QUOTA, 'grant_id': None,
                'activated_at': user.library_selected_at,
                'subscription_code': f"BG{free_code(user.id)}",
            }

    all_active_cards = gold_cards + plan_cards
    if all_active_cards:
        tests_quota = sum(c['tests_quota'] for c in all_active_cards)
        tests_remaining = sum(c['tests_remaining'] for c in all_active_cards)
        tests_used = tests_quota - tests_remaining
    else:
        tests_quota = 0
        tests_used = 0
        tests_remaining = 0

    mistakes_unlocked_by_test = {}       # not on Home any more; the engine of the program still writes in it (desktop/src/site/pages.js)
    mistakes_runs = {}       # solved Test / Mix runs that count for Mistakes
    mistakes_clean = {}      # nothing to solve now: no mistakes in the last two runs
    if user.has_active_plan() or free_cards:
        for tid, info in test_grant_info.items():
            grant_activated_at = info.get('activated_at')
            if not grant_activated_at:
                continue
            runs = TestResult.query.filter(
                TestResult.user_id == user.id,
                TestResult.test_id == tid,
                TestResult.test_type.in_(['test', 'mix']),
                TestResult.taken_at >= grant_activated_at,
            )
            cnt = runs.count()
            mistakes_runs[tid] = cnt
            mistakes_unlocked_by_test[tid] = cnt >= 2
            if cnt >= 2:
                from app.services.mistakes import wrong_in
                last_two = runs.order_by(TestResult.taken_at.desc()).limit(2).all()
                mistakes_clean[tid] = not wrong_in(db.session.get(Test, tid).get_playable_questions(), last_two)

    readiness = {}      # the scale of every test: services/readiness.py
    for tid in test_grant_info:
        solved = TestResult.query.filter_by(user_id=user.id, test_id=tid).order_by(TestResult.taken_at.desc()).all()
        readiness[tid] = scale_of([r for r in solved if not scope or scope.shows_result(r)])

    return {
        'readiness': readiness, 'splits': of_tests(user.id, [t for t in all_tests if t.id in test_grant_info]), 'split_range': SPLIT_RANGE, 'pass_percent': PASS_PERCENT,
        'refreshed': refreshed,
        'user': user, 'results': results,
        'total_tests': total_tests, 'tests': tests,
        'library_state': library_state,
        'plan_days_left': plan_days_left, 'mistakes_unlocked_by_test': mistakes_unlocked_by_test,
        'mistakes_runs': mistakes_runs, 'mistakes_clean': mistakes_clean,
        'tests_quota': tests_quota, 'tests_used': tests_used, 'tests_remaining': tests_remaining,
        'gold_cards': gold_cards, 'plan_cards': plan_cards, 'empty_cards': empty_cards, 'test_grant_info': test_grant_info,
        'all_cards': gold_cards + plan_cards + free_cards,
        'result_code_by_id': result_code_by_id,
        'plan_grant_codes': plan_grant_codes, 'gold_grant_codes': gold_grant_codes,
    }



def _empty_card(grant, plan_label, code, days_left, now, picks_left=None):
    """A dashboard card of a paid plan / code that has no test yet (no department, no test rows)."""
    return {
        'grant': grant, 'tests': [], 'days_left': days_left,
        'tests_remaining': quota_of(grant), 'tests_quota': quota_of(grant), 'unlimited': grant.quota is None,
        'department': grant.department if is_door(grant) else None, 'plan_label': plan_label, 'subscription_code': code,
        'picks_left': picks_left,      # set when some tests of the code are already chosen and the rest are still to pick
    }

# Rating Level has its own library section per department (library.js: DECK_RATINGS / ENGINE_RATINGS)
RATING_LEVEL_KEYS = {'deck': 'rating_deck', 'engine': 'rating_engine'}


def library_level_key(level, cat, level_map):
    """Library section key of a test: Rating Level -> the department's ratings section, others via LEVEL_MAP.
    A level the library does not know returns None (no guessed section)."""
    if (level or '').strip() == 'Rating Level':
        return RATING_LEVEL_KEYS[cat]
    return level_map.get(level) or level_map.get((level or '').strip())


def build_library_view_data(user, gold_flow, gold_first_test_id, gold_first_test_title):
    """Business логика за library() route — извлечена от
    app/routes/dashboard.py (Правило 4). Session четенето (gold_flow) става
    в route-а, тук е чиста бизнес логика над вече прочетените стойности.
    Връща (tests_data, library_state, gold_activation, clear_gold_session:bool)."""
    from app.models.plan_grant import PlanGrant
    from app.models.gold_grant import GoldGrant
    from app.models.promo_grant import PromoGrant
    from app.services.desktop_site import solve_state
    from app.services.promo_activation import flow_promo

    gold_activation = None
    clear_gold_session = False
    if gold_flow and gold_flow.get('code'):
        promo = flow_promo(user.id, gold_flow['code'])
        if promo:
            from app.services.promo_activation import open_code_grant
            open_grant = open_code_grant(user.id, promo)
            gold_activation = {
                'code': promo.code,
                'first_test_id': gold_first_test_id,
                'first_test_title': gold_first_test_title,
                'picks_left': code_picks_left(open_grant) if open_grant else None,    # the tests the code still allows to choose
            }
        else:
            clear_gold_session = True

    # Ако 7-дневният прозорец е изтекъл — рестартирай го автоматично със същия тест
    refreshed = user.library_refresh_if_expired()
    if refreshed:
        db.session.commit()

    all_tests_raw = Test.query.options(db.defer(Test.questions_json)).order_by(Test.category, Test.level).all()

    now = datetime.utcnow()
    active_grants = (PlanGrant.query
                      .filter(PlanGrant.user_id == user.id, PlanGrant.expires_at > now)
                      .order_by(PlanGrant.activated_at.desc())
                      .all())
    # БЪГ ФИКС: is_premium_plan/selected тестове тук се смятаха САМО от
    # PlanGrant (Basic/Plus) - GoldGrant и PromoGrant (Custom) изобщо не
    # се проверяваха. Резултат: Gold/Custom клиент падаше в legacy Free
    # клона по-долу, а вече избраните му тестове (записани в test_ids на
    # неговия GoldGrant/PromoGrant при активацията) никога не се показваха
    # като "избрани" в библиотеката - изглеждаше сякаш изборът не е минал.
    # compute_dashboard_view_data() по-горе вече прави тази проверка
    # коректно за 3-те типа - тук просто липсваше същата логика.
    active_gold_grants = (GoldGrant.query
                           .filter(GoldGrant.user_id == user.id, GoldGrant.expires_at > now)
                           .all())
    active_promo_grants = (PromoGrant.query
                            .filter(PromoGrant.user_id == user.id, PromoGrant.expires_at > now)
                            .all())
    is_premium_plan = user.has_active_plan() and bool(active_grants or active_gold_grants or active_promo_grants)

    from app.routes.dashboard import LEVEL_MAP
    tests_data = []
    for t in all_tests_raw:
        cat = department_of(t.category)
        level_key = library_level_key(t.level, cat, LEVEL_MAP)
        if level_key is None:
            # not shown in a wrong section: the error is logged so the test can be fixed in the admin editor
            current_app.logger.error('Library: test id=%s %r has unknown level %r - hidden from the library', t.id, t.title, t.level)
            continue
        tests_data.append({
            'id': t.id, 'title': t.title, 'category': cat,
            'level_key': level_key, 'question_count': t.question_count,
            'simulator_label': simulator_label(t.level),
            'tonnage': t.tonnage
        })

    if is_premium_plan:
        # Тест се избира САМО докато платеният план още няма зареден тест.
        # Веднъж зареден, тестът е фиксиран за този план - Библиотеката е
        # информативна; нов тест = нов платен план (без преизбиране).
        # Gold/Custom - избраното при активацията; план с отворен департамент - последните в Начало (services/department_access.py).
        already_selected_ids = [tid for g in active_grants + active_gold_grants + active_promo_grants for tid in shown_ids(g)]
        old_grants = [g for g in active_grants if not is_door(g)]
        waiting_grant = next((g for g in old_grants if g.library_test_id is None), None)
        from app.utils.grants import waiting_code_grants
        waiting_code = waiting_code_grants(user.id, now)
        library_state = {
            'is_premium': True,
            'selected_test_id': already_selected_ids[0] if already_selected_ids else None,
            'selected_test_ids': already_selected_ids,
            'awaiting_selection': waiting_grant is not None or bool(waiting_code),
            # По-точен флаг САМО за случая "изобщо няма избран тест още"
            # (напр. клиентът е платил и е затворил страницата преди избор).
            # awaiting_selection по-горе е "предозиран" - става True и когато
            # има само 1 активен grant с ВЕЧЕ избран тест (за да позволи
            # преизбиране), затова не е подходящ за еднократния popup.
            'needs_first_selection': not any(shown_ids(g) for g in active_grants),
            'solve': solve_state(compute_dashboard_view_data(user), user),          # what the menu Test / Mix / All Mistakes / Simulator may open
            'door': library_door(user),          # the department of the plan (js/library.js)
            # Има платен Basic/Plus план, който още чака свой тест (напр. току-що
            # платен, дори ако потребителят има ДРУГ, вече използван grant) ->
            # library.js не заключва тестовете, а ги показва като достъпни.
            'has_unassigned_plan_grant': waiting_grant is not None or bool(waiting_code),
            'days_left': user.effective_days_left(),
            'window_active': False,
            'simulator_available_today': user.library_simulator_available() and user.library_quota_remaining() > 0,
        }
    else:
        # Free поток - легаси поведение (1 избран тест/седмица). ОТ ПОПРАВКАТА
        # НАСАМ: library_refresh_if_expired() по-горе вече ИЗЧИСТВА избора
        # при изтичане (както Basic/Plus/Gold), затова user.library_window_active()
        # тук коректно е False след изтичане - картата изчезва и потребителят
        # вижда ЦЯЛАТА библиотека, за да избере нов тест.
        # Отделен edge case: дали текущият "свободен" избран тест реално идва от
        # ПРЕМИУМ историята му (същия test_id, който преди е бил избран в
        # изтекъл PlanGrant) - това означава, че клиентът никога не е избирал
        # този тест през истинския free поток, а просто вижда наследено
        # състояние от премиум плана си. Само тогава го изчистваме отделно.
        if user.library_test_id:
            was_premium_selection = PlanGrant.query.filter_by(
                user_id=user.id, library_test_id=user.library_test_id
            ).first() is not None
            if was_premium_selection and not is_premium_plan:
                user.library_test_id = None
                user.library_selected_at = None
                db.session.commit()

        library_state = {
            'is_premium': user.has_active_plan(),
            'selected_test_id': user.library_test_id,
            'selected_test_ids': [user.library_test_id] if user.library_test_id else [],
            'awaiting_selection': user.library_test_id is None,
            'needs_first_selection': False,
            'days_left': user.library_days_left(),
            'window_active': user.library_window_active(),
            'simulator_available_today': user.library_simulator_available() and user.library_quota_remaining() > 0,
        }

    return tests_data, library_state, gold_activation, clear_gold_session


def get_history_page(user, offset, limit, scope=None):
    """
    Извиква се от /api/history route-а (изкарано оттам - No business logic
    in routes/ правилото). Връща пагинирана, видима история на решените
    тестове на потребителя (с public/subscription код за всеки, ако е
    покрит от активен grant), плюс мета данни за пагинация.
    """
    import bisect
    from app.utils.grants import find_result_grant, has_running_plan, result_visible, auto_delete_expired_results
    from app.utils.codes import subscription_code
    from app.models.free_session import FreeSession

    # Опортюнистично почистване на резултати с изтекъл grant (>30 дни) —
    # не разчитаме само на зареждане на admin dashboard-а за това.
    auto_delete_expired_results()

    from app.services.all_mistakes import type_label

    now = datetime.utcnow()
    from app.utils.grant_cache import fetch_all_grants
    _all_gold, _all_promo, _all_plan = fetch_all_grants(user.id)
    gold_c = {user.id: _all_gold}
    promo_c = {user.id: _all_promo}
    plan_c = {user.id: _all_plan}
    free_c = {}
    grant_ts_cache = {}

    # Извличаме малко повече от нужното, за да компенсираме резултатите,
    # които ще бъдат скрити (grant изтекъл преди >30 дни), без да чупим
    # пагинацията — филтрираме in-memory и пълним до `limit`.
    all_results = (TestResult.query
                   .options(db.joinedload(TestResult.test))
                   .filter_by(user_id=user.id).order_by(TestResult.taken_at.desc())
                   .all())

    # #N трябва да е ПОРЕДЕН НОМЕР САМО за този потребител (1-вия му решен
    # тест = #1, 2-рия = #2 и т.н.), НЕ суровото TestResult.id (database
    # primary key, глобален за ВСИЧКИ потребители). #N вече се чете НАПРАВО
    # от r.user_seq (записан веднъж при submit) - гарантира, че номерацията
    # не се разбърква, ако стари резултати бъдат изтрити. Fallback към
    # старата "позиция сред оцелелите" логика само за много стари редове
    # отпреди тази промяна, на които user_seq все още е NULL.
    all_results_asc = sorted(all_results, key=lambda r: r.taken_at)
    user_seq_by_result_id = {r.id: idx + 1 for idx, r in enumerate(all_results_asc)}

    running = has_running_plan(user.id, now, gold_c, promo_c, plan_c)          # with a plan nothing leaves the history
    visible_results = []
    for r in all_results:
        status, grant = find_result_grant(r, now, gold_c, plan_c, promo_c, free_c)
        if running or result_visible(r, status, grant, now):
            if not scope or scope.shows_result(r):
                visible_results.append((r, status, grant))

    total_count = len(visible_results)
    page = visible_results[offset:offset + limit]

    items = []
    for r, status, grant in page:
        public_code = None
        if grant:
            if grant.id not in grant_ts_cache:
                # БЪГ ФИКС: FreeSession НЯМА test_id_list() (само Gold/Promo)
                # НИТО library_test_id (само PlanGrant) - има собствено
                # поле test_id. Старият fallback 'else [grant.library_test_id]'
                # грешно предполагаше, че всеки НЕ-Gold/Promo grant е
                # PlanGrant - гърмеше с AttributeError за Free потребители,
                # 500-ka на /api/history -> празна 'Last Results' кутия на
                # dashboard-а (fetch failing, нищо не се рендира).
                test_ids = covered_ids(grant)
                rows = (TestResult.query.with_entities(TestResult.taken_at)
                        .filter(TestResult.user_id == r.user_id, TestResult.test_id.in_(test_ids),
                                TestResult.taken_at >= grant.activated_at).all())
                grant_ts_cache[grant.id] = sorted(row[0] for row in rows)
            seq = bisect.bisect_right(grant_ts_cache[grant.id], r.taken_at)
            # БЪГ ФИКС: 'gold' if hasattr(test_id_list) else 'plan' третираше
            # FreeSession като PlanGrant - извикваше get_or_create_subscription_code
            # ('plan', grant.id), генерирайки РЕАЛЕН subscription код с 'plan'
            # residue (виж app/utils/codes.py::subscription_code - 'plan' е
            # default residue за непознат тип!) - реален риск от колизия с
            # истински PlanGrant кодове, при това код, който Free потребител
            # никога не би трябвало да вижда (нямат платен абонамент).
            if isinstance(grant, FreeSession):
                base_code = f"BG{free_code(r.user_id)}"
            elif hasattr(grant, 'test_id_list'):
                # ПОПРАВКА (същия клас бъг като dashboard картите): за Gold не
                # преизчисляваме код от grant.id - ползваме РЕАЛНИЯ активиран
                # код (grant.promo_code), запазен веднъж при активирането.
                base_code = grant.promo_code or subscription_code(grant.id, grant_type='gold')
            else:
                base_code = get_or_create_subscription_code('plan', grant.id)
            public_code = f"{base_code}{r.taken_at.strftime('%d%m%y')}-{seq:03d}"

        items.append({
            'title': r.test.title[:45] + ('...' if len(r.test.title) > 45 else ''),
            'taken_at': r.taken_at.strftime('%d.%m.%Y %H:%M'),
            'percent': r.percent,
            'score': r.score,
            'total': r.total,
            'passed': r.passed,
            'test_type': type_label(r.test_type),
            'result_id': r.id,
            'display_seq': r.user_seq or user_seq_by_result_id.get(r.id, r.id),
            'display_id': public_code or r.display_id,
            'test_id': r.test_id
        })

    return {
        'items': items,
        'has_more': (offset + limit) < total_count,
        'total_count': total_count,
    }


def search_library_tests(query, limit=20):
    """
    Извиква се от /library/search route-а (изкарано оттам - No business
    logic in routes/ правилото). Търси тестове по заглавие (case-insensitive
    substring match), връща опростен списък за autocomplete UI-то.
    """
    if len(query) < 2:
        return []
    results = Test.query.filter(Test.title.ilike(f'%{query}%')).limit(limit).all()
    return [{
        'id': t.id,
        'title': t.title,
        'category': t.category,
        'question_count': t.question_count,
    } for t in results]
