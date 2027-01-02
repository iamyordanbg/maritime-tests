"""
app/services/test_progress.py
=============================
Незавършени тестове: запазване, продължаване, изтриване (модел TestProgress). Един запис за потребител, тест и вид решаване.
"""
import json
from datetime import datetime

from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.test import Test
from app.models.test_progress import TestProgress
from app.services.department_access import on_home
from app.services.test_split import is_current, label_of, read_kind
from app.services.all_mistakes import RUN_MIX, RUN_TEST, RUN_WRONG, entitlement_for_test, excluded_ids

MISTAKE_RUNS = (RUN_TEST, RUN_MIX, RUN_WRONG)
TYPES = ('test', 'mix', 'mistakes', 'simulator') + MISTAKE_RUNS
def _known(kind):
    return kind in TYPES or bool(read_kind(kind))


MAX_SECONDS = 7 * 24 * 3600


def _number(value):
    return min(max(int(value), 0), MAX_SECONDS) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def _clean(test, data):
    """(question ids, answers) that belong to the test, or None when there is nothing to keep."""
    options = {str(q['id']): (q['id'], len(q.get('options') or [])) for q in test.get_playable_questions()}
    ids, answers = data.get('question_ids'), data.get('answers')
    if not isinstance(ids, list) or not isinstance(answers, dict):
        return None
    ids = [options[k][0] for k in dict.fromkeys(str(i) for i in ids) if k in options]
    asked = {str(i) for i in ids}
    answers = {k: v for k, v in answers.items() if k in asked and type(v) is int and 0 <= v < options[k][1]}
    return (ids, answers) if ids and answers else None


def save(user, test_id, kind, data):
    """Keeps the state of a test that is being solved. False = nothing to keep (unknown test or kind, no answers)."""
    test = db.session.get(Test, test_id) if _known(kind) and isinstance(data, dict) else None
    kept = _clean(test, data) if test else None
    if not kept or not _allowed(user, test, kind) or not is_current(user.id, test_id, kind):
        return False
    values = dict(question_ids_json=json.dumps(kept[0]), answers_json=json.dumps(kept[1]), at=min(_number(data.get('at')), len(kept[0]) - 1),
                  seconds=_number(data.get('seconds')), shuffled=bool(data.get('shuffled')), revealed=bool(data.get('revealed')), saved_at=datetime.utcnow())
    mine = TestProgress.query.filter_by(user_id=user.id, test_id=test_id, type=kind)
    if not mine.update(values):
        try:
            db.session.add(TestProgress(user_id=user.id, test_id=test_id, type=kind, **values))
            db.session.commit()
            return True
        except IntegrityError:          # two requests at once: the other one made the row
            db.session.rollback()
            mine.update(values)
    db.session.commit()
    return True


def _as_dict(p):
    return {'test_id': p.test_id, 'type': p.type, 'question_ids': json.loads(p.question_ids_json), 'answers': json.loads(p.answers_json),
            'at': p.at, 'seconds': p.seconds, 'shuffled': p.shuffled, 'revealed': bool(p.revealed), 'saved_at': p.saved_at.isoformat()}


def of(user, test_id, kind):
    p = TestProgress.query.filter_by(user_id=user.id, test_id=test_id, type=kind).first()
    return _as_dict(p) if p else None


def drop(user_id, test_id, kind, until=None):
    """Finished or started again (not committed). until: only what was saved before that time (a result that came later from the program)."""
    query = TestProgress.query.filter_by(user_id=user_id, test_id=test_id, type=kind)
    if until:
        query = query.filter(TestProgress.saved_at <= until)
    query.delete()


def _allowed(user, test, kind):
    """The user has the test (and All Mistakes for it) now."""
    from app.permissions.roles import user_can_access_test
    if kind in MISTAKE_RUNS:
        ent = entitlement_for_test(user, test.id)
        return bool(ent) and ent['mode'] in ('active', 'pass')
    return user_can_access_test(user, test)


def unfinished(user):
    """What can go on now, newest first, with the title of the test."""
    rows = TestProgress.query.filter_by(user_id=user.id).order_by(TestProgress.saved_at.desc()).all()
    out = []
    for p in rows:
        test = db.session.get(Test, p.test_id)
        if test and _allowed(user, test, p.type) and on_home(user, test.id):          # a closed test comes back when it is chosen again
            out.append(_as_dict(p) | {'title': test.title})
    return out


PLACE = {'test': '', 'mix': '?shuffle=true', 'simulator': '/simulator',
         RUN_TEST: '/all-mistakes', RUN_MIX: '/all-mistakes?order=mix', RUN_WRONG: '/all-mistakes?order=mistakes'}
NAME = {'test': ('Test',), 'mix': ('Mix',), 'simulator': ('Simulator',), RUN_TEST: ('All Mistakes',), RUN_MIX: ('All Mistakes',), RUN_WRONG: ('All Mistakes', 'Mistakes')}


def started_buttons(items):
    """items: unfinished(user). {address of a button on Home or All Mistakes: where it goes on, how much is done} for the tests that were started (templates/user/_go_button.html).
    Test goes on also with a Mix, Load with a shuffled run: the one that was left last."""
    out = {}
    for p in reversed(items):          # the newest comes last and stays
        part = read_kind(p['type'])
        if not part and p['type'] not in PLACE:
            continue          # the mistakes of one test have no button: js/unfinished-tests.js
        place = f'?part={part[0]}' if part else PLACE[p['type']]
        button = '' if p['type'] == 'mix' else '/all-mistakes' if p['type'] == RUN_MIX else place
        done, count = len(p['answers']), len(p['question_ids'])
        out[f"/test/{p['test_id']}{button}"] = {'href': f"/test/{p['test_id']}{place}", 'done': done, 'count': count, 'percent': round(100 * done / count, 1),
                                                'name': [label_of(p['type'])] if part else NAME[p['type']]}
    return out


def everything(user):
    """All of them, for the Windows program: it has its own rules for what can be opened."""
    return [_as_dict(p) for p in TestProgress.query.filter_by(user_id=user.id).all()]


def questions_to_resume(user, test, kind):
    """The questions of the kept test in their order (without the ones that left the test or All Mistakes meanwhile); [] = nothing kept."""
    p = of(user, test.id, kind)
    if not p:
        return []
    out = excluded_ids(user.id, test.id) if kind in MISTAKE_RUNS else set()
    by_id = {str(q['id']): q for q in test.get_playable_questions()}
    return [by_id[str(i)] for i in p['question_ids'] if str(i) in by_id and str(i) not in out]
