"""
app/services/department_access.py
=================================
Basic, Plus и Gold от 31.12.2026: планът отваря ЕДИН департамент ("вратата"). Първият избран тест решава кой; той стои отворен до края на плана,
другият остава затворен. От него се избират всички тестове, а в Начало и Всички грешки стоят последните HOME_TESTS избрани, най-новият отгоре.
Затвореният тест само излиза от списъка: прогресът, историята, грешките и броят решавания остават.

Единственото място, което знае какво покрива един grant. Двата вида:
  - by_department=True  - новите планове: department + test_ids (избраните, най-новият пръв);
  - by_department=False - старите покупки и Custom кодовете: само изброените в тях тестове.
"""
import json
from datetime import datetime

from flask import has_request_context, request

from app.extensions import db
from app.models.test import Test
from app.services.plans import HOME_TESTS, PLANS

# "Без лимит" в сметките (картите и програмата за Windows изваждат от число); в базата е NULL.
UNLIMITED = 1_000_000


def department_of(category):
    """'deck' / 'engine' of a test (the old Bulgarian names too)."""
    c = (category or '').lower().strip()
    return 'deck' if 'deck' in c or 'палуб' in c else 'engine'


def _departments():
    """{test id: department} of all tests, read once per request."""
    box = request.environ if has_request_context() else {}
    if 'maradtest.departments' not in box:
        box['maradtest.departments'] = {i: department_of(c) for i, c in db.session.query(Test.id, Test.category).order_by(Test.id)}
    return box['maradtest.departments']


# ---------------------------------------------------------------------------
# What a grant covers
# ---------------------------------------------------------------------------

def is_door(grant):
    return bool(getattr(grant, 'by_department', False))


def _listed(grant):
    """The tests written in the grant; a door: the chosen ones, newest first."""
    if hasattr(grant, 'test_ids'):
        try:
            ids = json.loads(grant.test_ids or '[]')
        except ValueError:
            ids = []
        if is_door(grant) or not hasattr(grant, 'library_test_id'):
            return ids
    test_id = getattr(grant, 'library_test_id', None) or getattr(grant, 'test_id', None)          # an old Basic / Plus; a Free session
    return [test_id] if test_id else []


def covered_ids(grant):
    """Every test the grant gives: the whole department of a door, otherwise the listed tests."""
    if not is_door(grant):
        return _listed(grant)
    return [i for i, d in _departments().items() if d == grant.department] if grant.department else []


def covers(grant, test_id):
    if not is_door(grant):
        return test_id in _listed(grant)
    return bool(grant.department) and _departments().get(test_id) == grant.department


def shown_ids(grant):
    """The tests on Home and All Mistakes: of a door the last HOME_TESTS chosen, newest first."""
    if not is_door(grant):
        return _listed(grant)
    known = _departments()
    return [i for i in _listed(grant) if i in known][:HOME_TESTS]


def offline_ids(grant):
    """The tests the Windows program may keep: all of the plan, or only the last ones on Home (PLANS[...]['offline_tests'])."""
    limit = PLANS[getattr(grant, 'plan', 'gold')]['offline_tests'] if is_door(grant) else None
    return shown_ids(grant)[:limit] if limit else covered_ids(grant)


def quota_of(grant):
    """Solves the grant allows (of a door: for every test)."""
    return UNLIMITED if grant.quota is None else grant.quota


# ---------------------------------------------------------------------------
# The door of a user
# ---------------------------------------------------------------------------

def active_doors(user):
    """The active plans that open a department, newest first."""
    doors = [g for g in user.active_plan_grants() + user.active_gold_grants() if is_door(g)]
    return sorted(doors, key=lambda g: g.activated_at, reverse=True)


def door_for(user, test_id):
    """The active plan that has the department of this test open, or None."""
    return next((g for g in active_doors(user) if covers(g, test_id)), None)


def waiting_door(user):
    """An active plan that still has no department, or None."""
    return next((g for g in active_doors(user) if not g.department), None)


def refuses(user, test_id):
    """The user has a department open and this test is not in it (nor in an older plan or a code)."""
    active = user.active_plan_grants() + user.active_gold_grants() + user.active_promo_grants()
    if not any(is_door(g) for g in active) or any(covers(g, test_id) for g in active):
        return False
    return not any(not is_door(g) and not _listed(g) for g in active)          # an old plan that waits for its test may take it


def _write(grant, ids):
    grant.test_ids = json.dumps(ids)
    from app.utils.grant_cache import invalidate_cached_grants
    invalidate_cached_grants(grant.user_id)


def choose(grant, test):
    """The test goes to the top of the list; the first one opens its department. False: the department is not the one of the plan. The caller commits."""
    department = department_of(test.category)
    if grant.department and grant.department != department:
        return False
    grant.department = department
    _write(grant, [test.id] + [i for i in _listed(grant) if i != test.id])
    return True


def close(user, test_id):
    """Takes the test out of the list; the ones under it move up and the next older one is seen again. The caller commits."""
    changed = False
    for g in active_doors(user):
        ids = _listed(g)
        if test_id in ids:
            _write(g, [i for i in ids if i != test_id])
            changed = True
    return changed


def note_opened(user, test):
    """A test that is opened from the Library or by address and is not on Home goes to the top of it. The caller commits."""
    door = door_for(user, test.id)
    if door and test.id not in shown_ids(door):
        choose(door, test)


def on_home(user, test_id):
    """False only for a test of the open department that is closed or pushed out of the list."""
    active = [g for g in user.active_plan_grants() + user.active_gold_grants() + user.active_promo_grants() if covers(g, test_id)]
    return not active or any(not is_door(g) or test_id in shown_ids(g) for g in active)


def library_door(user):
    """What the Library needs: {'department': 'engine' / None, 'until': '30.06.2027'} or None (no such plan)."""
    doors = active_doors(user)
    if not doors:
        return None
    door = next((g for g in doors if g.department), doors[0])
    return {'department': door.department, 'until': door.expires_at.strftime('%d.%m.%Y')}


# ---------------------------------------------------------------------------
# Cards of Home
# ---------------------------------------------------------------------------

def days_left(grant, now=None):
    import math
    return max(0, math.ceil((grant.expires_at - (now or datetime.utcnow())).total_seconds() / 86400))


def home_card(grant, user_id, tests, plan_label, code, now):
    """The card of a door: a row with its own counter and a close button for every shown test. No test: the empty card asks for one."""
    from app.utils.grants import grant_test_usage
    by_id = {t.id: t for t in tests}
    rows = [by_id[i] for i in shown_ids(grant) if i in by_id]
    quota, used = quota_of(grant), grant_test_usage(grant, user_id, [t.id for t in rows])
    per_test = {i: {'remaining': max(0, quota - n), 'quota': quota} for i, n in used.items()}
    return {'grant': grant, 'tests': rows, 'days_left': days_left(grant, now), 'per_test': per_test, 'closable': True, 'unlimited': grant.quota is None,
            'tests_remaining': sum(p['remaining'] for p in per_test.values()) if rows else quota, 'tests_quota': quota * max(1, len(rows)),
            'department': grant.department, 'plan_label': plan_label, 'subscription_code': code}
