"""
app/services/all_mistakes.py
============================
"All Mistakes": всички допуснати грешки по даден тест от активирането на плана му, събрани
в отделен тест.

Кой има функцията (по grant, за тестовете на този grant):
  - Basic/Plus (PlanGrant): ако PLANS[plan]['all_mistakes'] е включено;
  - Gold (GoldGrant): ако PLANS['gold']['all_mistakes'] е включено;
  - Custom Promo (PromoGrant): само ако промо кодът е създаден с включена функция.

Планове БЕЗ функцията (Custom код без отметката): тестът им се показва като карта в режим 'offer' (заключена, не се отваря),
а срещу допълнително плащане (всеки платен достъп, виж all_mistakes_pass.py) става 'pass' - без нужда
от 10-те решени теста, защото клиентът е платил.

Отключва се за тест след ALL_MISTAKES['unlock_tests'] решени Test/Mix по него.
Режими на достъп за тест (виж entitlements):
  - 'active'  - абонаментът е активен: преглед + решаване, всяко решаване харчи 1 кредит от квотата;
  - 'review'  - до ALL_MISTAKES['review_days'] след края му: само преглед на грешките (с верните
                отговори); решаването иска платен достъп (виж all_mistakes_pass.py);
  - 'pass'    - платен достъп (ALL_MISTAKES['days'] дни, ALL_MISTAKES['tests_quota'] решавания).
Грешките се трупат до края на абонамента; списъкът се смята на момента от TestResult.answers_json.
"""

import json
from datetime import datetime, timedelta

from app.extensions import db
from app.models.all_mistakes_exclusion import AllMistakesExclusion
from app.models.all_mistakes_pass import AllMistakesPass
from app.models.gold_grant import GoldGrant
from app.models.plan_grant import PlanGrant
from app.models.promo_grant import PromoGrant
from app.models.result import TestResult
from app.models.test import Test
from app.services.department_access import covered_ids, is_door, shown_ids
from app.services.mistakes import wrong_in
from app.services.plans import PLANS, ALL_MISTAKES
from app.utils.codes import get_or_create_subscription_code
from app.utils.grants import grant_plan_label

TEST_TYPE = 'all_mistakes'          # results saved before the way of solving was kept (28.12.2026)
RUN_TEST, RUN_MIX, RUN_WRONG = 'all_mistakes_test', 'all_mistakes_mix', 'all_mistakes_wrong'
RUN_TYPES = (TEST_TYPE, RUN_TEST, RUN_MIX, RUN_WRONG)          # everything that is a run of All Mistakes
# "Mistakes" of All Mistakes: the questions answered wrongly in at least one of the last runs of these kinds (like Mistakes of a test)
AGAIN_TYPES = (TEST_TYPE, RUN_TEST, RUN_MIX)
AGAIN_RUNS = 2

UNLOCK_TEST_TYPES = ('test', 'mix')

# Етикети на типовете решаване - единствено място (ползва се от History, Result review, Dashboard).
TEST_TYPE_LABELS = {
    'test': 'Test', 'mix': 'Mix', 'mistakes': 'Mistakes',
    'all_mistakes': 'All Mistakes', RUN_TEST: 'All Mistakes', RUN_MIX: 'All Mistakes',          # Load, in order / shuffled
    RUN_WRONG: 'All Mistakes · Mistakes', 'simulator': 'Simulator',
}


def grant_test_ids(grant):
    """Тестовете, за които важи даден grant (services/department_access.py)."""
    return covered_ids(grant)


def _results(user_id, test_ids, since):
    return TestResult.query.filter(TestResult.user_id == user_id, TestResult.test_id.in_(test_ids),
                                   TestResult.taken_at >= since)


def quota_used(user_id, test_ids, since):
    """Колко кредита от квотата са изразходвани: всички решавания по тези тестове (включително
    All Mistakes - всяко харчи 1). Единственото място, което брои квота - ползва се от картите,
    My Usage и проверката за заключване."""
    if not test_ids:
        return 0
    return _results(user_id, test_ids, since).count()


def unlock_progress(user_id, test_id, start):
    """(решени обикновени теста, нужни) за отключване на All Mistakes по този тест."""
    query = TestResult.query.filter(TestResult.user_id == user_id, TestResult.test_id == test_id,
                                    TestResult.test_type.in_(UNLOCK_TEST_TYPES))
    if start:
        query = query.filter(TestResult.taken_at >= start)
    return query.count(), ALL_MISTAKES['unlock_tests']


def is_unlocked(user_id, test_id, start):
    solved, needed = unlock_progress(user_id, test_id, start)
    return solved >= needed


def plan_has_all_mistakes(plan_key):
    """Функцията е ли включена в плана - единственият източник е PLANS[...]['all_mistakes']."""
    return bool(PLANS.get(plan_key, {}).get('all_mistakes'))


def apply_promo_flags(grant, promo):
    """Копира флаговете на Custom промо кода (All Mistakes, офлайн) в PromoGrant при активация (GoldGrant няма такива)."""
    if isinstance(grant, PromoGrant):
        grant.all_mistakes = bool(getattr(promo, 'all_mistakes', False))
        grant.offline = bool(getattr(promo, 'offline', False))


def _status(grant, now):
    """'active' / 'review' (в рамките на review_days след края) / None за даден grant."""
    if not grant.expires_at:
        return None
    if grant.expires_at > now:
        return 'active'
    if now <= grant.expires_at + timedelta(days=ALL_MISTAKES['review_days']):
        return 'review'
    return None


def _grants_with_feature(user_id, featured=True):
    """(grant, [test_id, ...]) за всеки grant на потребителя, който включва (featured=True) или НЕ
    включва (featured=False) функцията."""
    out = []
    for g in PlanGrant.query.filter_by(user_id=user_id).all():
        if plan_has_all_mistakes(g.plan) == featured and grant_test_ids(g):
            out.append((g, grant_test_ids(g)))
    gold_has = plan_has_all_mistakes('gold')
    for g in GoldGrant.query.filter_by(user_id=user_id).all():
        if gold_has == featured:
            out.append((g, grant_test_ids(g)))
    for g in PromoGrant.query.filter_by(user_id=user_id, all_mistakes=featured).all():
        out.append((g, g.test_id_list()))
    return out


def is_open(user_id, test_id, ent):
    """Може ли клиентът да види/реши грешките: отключен е (10 решени) или е платил допълнително,
    докато планът му няма функцията ('extra', режим 'pass')."""
    return (ent['mode'] == 'pass' and bool(ent.get('extra'))) or is_unlocked(user_id, test_id, ent['start'])


def entitlements(user, now=None):
    """{test_id: {...}} за тестовете, до които потребителят има достъп до All Mistakes сега.

    Ключове: mode ('active'/'pass'/'review'), grant (активният, иначе най-късно изтеклият), start
    (най-ранното активиране), sub_end (край на абонамента - до него се трупат грешки), ends_at
    (до кога важи режимът), pass_ (активният платен достъп или None).
    Няколко grant-а за един тест: старт = най-ранният, край на абонамента = най-късният.
    """
    now = now or datetime.utcnow()
    per_test = {}
    for grant, test_ids in _grants_with_feature(user.id):
        for tid in test_ids:
            per_test.setdefault(tid, []).append(grant)
    passes = {p.test_id: p for p in AllMistakesPass.query.filter(
        AllMistakesPass.user_id == user.id, AllMistakesPass.expires_at > now).all()}
    result = {}
    # Тестове само по планове БЕЗ функцията: 'offer' (заключена карта) или 'pass' (платен достъп).
    plain = {}
    for grant, test_ids in _grants_with_feature(user.id, featured=False):
        for tid in test_ids:
            if tid not in per_test:
                plain.setdefault(tid, []).append(grant)
    for tid, grants in plain.items():
        starts = [g.activated_at for g in grants if g.activated_at]
        base = {'start': min(starts) if starts else None, 'sub_end': max(g.expires_at for g in grants),
                'pass_': passes.get(tid), 'extra': True}
        latest = max(grants, key=lambda g: g.expires_at)
        if tid in passes:
            result[tid] = dict(base, mode='pass', grant=latest, ends_at=passes[tid].expires_at)
        elif any(_status(g, now) == 'active' for g in grants):
            result[tid] = dict(base, mode='offer', grant=latest, ends_at=latest.expires_at)
    for tid, grants in per_test.items():
        statuses = [(g, _status(g, now)) for g in grants]
        active = [g for g, st in statuses if st == 'active']
        review = [g for g, st in statuses if st == 'review']
        starts = [g.activated_at for g in grants if g.activated_at]
        base = {'start': min(starts) if starts else None, 'sub_end': max(g.expires_at for g in grants),
                'pass_': passes.get(tid)}
        if active:
            grant = max(active, key=lambda g: g.expires_at)
            result[tid] = dict(base, mode='active', grant=grant, ends_at=grant.expires_at)
        elif tid in passes:
            grant = max(grants, key=lambda g: g.expires_at)
            result[tid] = dict(base, mode='pass', grant=grant, ends_at=passes[tid].expires_at)
        elif review:
            grant = max(review, key=lambda g: g.expires_at)
            result[tid] = dict(base, mode='review', grant=grant,
                               ends_at=grant.expires_at + timedelta(days=ALL_MISTAKES['review_days']))
    return result


def wrong_question_ids(user_id, test, start=None, until=None):
    """Множество от id (str) на въпроси, отговорени грешно поне веднъж в решение на теста между
    `start` и `until` (края на абонамента - след него нови грешки не се добавят)."""
    questions = {str(q['id']): q for q in test.get_questions()}
    query = TestResult.query.filter_by(user_id=user_id, test_id=test.id)
    if start:
        query = query.filter(TestResult.taken_at >= start)
    if until:
        query = query.filter(TestResult.taken_at <= until)
    wrong = set()
    for res in query.all():
        try:
            answers = json.loads(res.answers_json or '{}')
        except ValueError:
            continue
        for qid, idx in answers.items():
            q = questions.get(str(qid))
            if not q:
                continue
            try:
                correct = q['options'][int(idx)]['isCorrect']
            except (IndexError, KeyError, ValueError, TypeError):
                correct = False
            if not correct:
                wrong.add(str(qid))
    return wrong


def entitlement_for_test(user, test_id, now=None):
    """Entitlement dict за теста или None (няма достъп до функцията за него)."""
    return entitlements(user, now).get(test_id)


def mistakes_of(user_id, test, ent):
    """Грешките по теста за дадения entitlement (до края на абонамента)."""
    return wrong_question_ids(user_id, test, ent['start'], ent['sub_end'])


def excluded_ids(user_id, test_id):
    """Множество от id (str) на въпроси, махнати от решаването (остават във 'View answers')."""
    rows = AllMistakesExclusion.query.filter_by(user_id=user_id, test_id=test_id).all()
    return {r.question_id for r in rows}


def solve_ids(user_id, test, ent):
    """Въпросите, които се генерират за решаване: всички грешки без махнатите."""
    return mistakes_of(user_id, test, ent) - excluded_ids(user_id, test.id)


def again(user_id, test, ent):
    """(number of the last runs of All Mistakes that count, ids answered wrongly in them, also the ones left out of solving)."""
    query = TestResult.query.filter(TestResult.user_id == user_id, TestResult.test_id == test.id, TestResult.test_type.in_(AGAIN_TYPES))
    if ent['start']:
        query = query.filter(TestResult.taken_at >= ent['start'])
    runs = query.order_by(TestResult.taken_at.desc()).limit(AGAIN_RUNS).all()
    return len(runs), wrong_in(test.get_playable_questions(), runs)


def set_excluded(user_id, test, ent, question_id, excluded):
    """Маха/връща въпрос от решаването. False, ако въпросът не е сред грешките по теста."""
    qid = str(question_id)
    if qid not in mistakes_of(user_id, test, ent):
        return False
    row = AllMistakesExclusion.query.filter_by(user_id=user_id, test_id=test.id, question_id=qid).first()
    if excluded and not row:
        db.session.add(AllMistakesExclusion(user_id=user_id, test_id=test.id, question_id=qid))
    elif not excluded and row:
        db.session.delete(row)
    db.session.commit()
    return True


def pass_runs_used(user_id, p):
    """Колко решавания на All Mistakes са изразходвани от платения достъп."""
    return TestResult.query.filter(TestResult.user_id == user_id, TestResult.test_id == p.test_id,
                                   TestResult.test_type.in_(RUN_TYPES),
                                   TestResult.taken_at >= p.activated_at).count()


def submit_decision(user, test_id):
    """Може ли да се запише решаване на All Mistakes. Връща (грешка|None, съобщение, skip_quota).

    skip_quota: решаването е по платен достъп - има собствен брояч и не пипа квотата на плана."""
    ent = entitlement_for_test(user, test_id)
    if ent is None or not is_open(user.id, test_id, ent):
        return 'not_allowed', 'All Mistakes is not available for this test yet.', False
    if ent['mode'] == 'offer':
        return 'purchase_required', 'All Mistakes is not included in your plan - buy extra access to use it.', False
    if ent['mode'] == 'review':
        return 'purchase_required', 'Your subscription has ended - buy All Mistakes access to solve.', False
    if ent['mode'] == 'pass':
        if pass_runs_used(user.id, ent['pass_']) >= ent['pass_'].quota:
            return 'quota_exceeded', 'You have used all solves of your All Mistakes access.', False
        return None, '', True
    return None, '', False


def card_head(grant):
    """(код на абонамента, етикет на плана) за главата на картата - както на картите на "Начало"."""
    if isinstance(grant, PlanGrant):
        return get_or_create_subscription_code('plan', grant.id), grant.plan.capitalize()
    return grant.promo_code or get_or_create_subscription_code('gold', grant.id), grant_plan_label(grant)


def summary(user, now=None, scope=None):
    """Редове за страницата: по един на тест с достъп (брой грешки, режим, остатък)."""
    # a plan that opens a department: only the tests that are on Home, in the same order (newest first)
    ents = {tid: e for tid, e in entitlements(user, now).items() if not is_door(e['grant']) or tid in shown_ids(e['grant'])}
    if not ents:
        return []
    tests = {t.id: t for t in Test.query.filter(Test.id.in_(list(ents))).all()}
    rows = []
    for tid, ent in ents.items():
        test = tests.get(tid)
        if not test or (scope and not scope.shows_test(tid)):
            continue
        solved, needed = unlock_progress(user.id, tid, ent['start'])
        unlocked = is_open(user.id, tid, ent)
        p = ent['pass_']
        code, plan_label = card_head(ent['grant'])
        again_runs, again_ids = again(user.id, test, ent)
        rows.append({'code': code, 'plan_label': plan_label, 'department': (test.category or '').lower(),
                     'closable': is_door(ent['grant']) and ent['mode'] == 'active',
                     'place': shown_ids(ent['grant']).index(tid) if is_door(ent['grant']) else -1,
                     'test': test, 'mode': ent['mode'], 'unlocked': unlocked,
                     'tests_to_go': max(0, needed - solved), 'solved': solved, 'needed': needed,
                     'wrong_count': len(mistakes_of(user.id, test, ent)),
                     'again_runs': again_runs, 'again_count': len(again_ids - excluded_ids(user.id, test.id)),
                     'ends_at': ent['ends_at'], 'offer': ent['mode'] == 'offer',
                     'pass_left': max(0, p.quota - pass_runs_used(user.id, p)) if p else None,
                     'pass_quota': p.quota if p else None})
    rows.sort(key=lambda r: (r['place'], r['test'].title))
    return rows


def library_state(user, test_ids):
    """{test id: why its All Mistakes cannot be opened from the menu of the Library now, '' = it opens} (texts: js/library.js)."""
    ents, out = entitlements(user), {}
    for tid in test_ids:
        ent = ents.get(tid)
        if not ent or ent['mode'] in ('offer', 'review'):
            out[tid] = 'not_included'
        elif not is_open(user.id, tid, ent):
            solved, needed = unlock_progress(user.id, tid, ent['start'])
            out[tid] = f'solve_{needed - solved}'
        else:
            out[tid] = '' if mistakes_of(user.id, db.session.get(Test, tid), ent) else 'none'
    return out
