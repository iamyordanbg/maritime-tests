"""
app/services/test_split.py
==========================
Тест на части (Начало, колелцето на теста): от 1/2 до 1/8.

- Докато е разделен, целият тест не се пуска, само частите му. Решена част избледнява; щом се решат всички, светват отново (нов кръг).
- Скалата на Начало получава резултат чак когато кръгът е пълен: всички части заедно са едно решаване на целия тест (finished_rounds).
- Върнат цял и разделен пак на същия брой, тестът продължава кръга; друг брой започва нов.
Видът на решаването е "part_2_4" (част 2 от 4) - в TestResult.test_type и в TestProgress.type.
"""
import re

from app.extensions import db
from app.models.result import TestResult
from app.models.test_progress import TestProgress
from app.models.test_split import TestSplit

PARTS = range(2, 9)
SPLIT_RANGE = [PARTS[0], PARTS[-1]]          # for js/test-split.js
MIN_QUESTIONS = 100          # под този брой тестът не се дели
_KIND = re.compile(r'part_([2-8])_([2-8])|part_(1)_([2-8])')


def kind_of(part, parts):
    return f'part_{part}_{parts}'


def read_kind(kind):
    """(part, parts) of "part_2_4", or None."""
    m = _KIND.fullmatch(kind or '')
    if not m:
        return None
    part, parts = (int(x) for x in m.groups() if x)
    return (part, parts) if part <= parts else None


def label_of(kind):
    """'Part 2/4' for the lists of results, or None."""
    found = read_kind(kind)
    return 'Part {}/{}'.format(*found) if found else None


def can_split(question_count):
    return (question_count or 0) > MIN_QUESTIONS


def start_of(total, part, parts):
    """How many questions are before the part; the parts differ by one question at most, the bigger ones are first."""
    size, more = divmod(total, parts)
    return (part - 1) * size + min(part - 1, more)


def questions_of(questions, part, parts):
    return questions[start_of(len(questions), part, parts):start_of(len(questions), part + 1, parts)]


# ---------------------------------------------------------------------------
# The split of a user
# ---------------------------------------------------------------------------

def _row(user_id, test_id):
    return TestSplit.query.filter_by(user_id=user_id, test_id=test_id).first()


def solved_parts(split):
    """The parts that are solved in the round that goes on."""
    rows = (db.session.query(TestResult.test_type)
            .filter(TestResult.user_id == split.user_id, TestResult.test_id == split.test_id, TestResult.part_round == split.round))
    return sorted({found[0] for found in (read_kind(kind) for kind, in rows) if found and found[1] == split.parts})


def _as_dict(split, total):
    """size = the questions of a part (the bigger ones, when they are not equal)."""
    return {'total': total, 'parts': split.parts, 'size': -(-total // split.parts), 'active': split.active, 'solved': solved_parts(split)}


def of_tests(user_id, tests):
    """{test id: {'total', 'parts', 'active', 'solved'}} of the tests that can be split (Home); parts None = never split."""
    out = {t.id: {'total': t.question_count, 'parts': None, 'active': False, 'solved': []} for t in tests if can_split(t.question_count)}
    for row in TestSplit.query.filter(TestSplit.user_id == user_id, TestSplit.test_id.in_(list(out))).all() if out else []:
        out[row.test_id].update(_as_dict(row, out[row.test_id]['total']))
    return out


def open_part(user_id, test_id, part):
    """The split when this part can be solved now, otherwise None."""
    split = _row(user_id, test_id)
    return split if split and split.active and 1 <= part <= split.parts and part not in solved_parts(split) else None


def choose(user_id, test, parts):
    """The test is solved in so many parts from now on. None: it cannot be split like that. The caller commits."""
    if parts not in PARTS or not can_split(len(test.get_playable_questions())):
        return None
    split = _row(user_id, test.id)
    if not split:
        split = TestSplit(user_id=user_id, test_id=test.id, parts=parts, round=1)
        db.session.add(split)
    elif split.parts != parts:          # another division: the parts solved so far belong to the old one
        split.parts, split.round = parts, split.round + 1
        TestProgress.query.filter(TestProgress.user_id == user_id, TestProgress.test_id == test.id, TestProgress.type.like('part%')).delete()
    split.active = True
    db.session.flush()
    return _as_dict(split, test.question_count)


def turn_off(user_id, test_id):
    """The whole test again. The caller commits."""
    split = _row(user_id, test_id)
    if split:
        split.active = False


def note_solved(result, round_):
    """A part was solved (the result is added, not committed): it joins the round it was opened in; the last one of a round starts the next."""
    split = _row(result.user_id, result.test_id)
    if not split or not read_kind(result.test_type):
        return
    result.part_round = round_ if type(round_) is int and 1 <= round_ <= split.round else split.round
    db.session.flush()
    if len(solved_parts(split)) == split.parts:
        split.round += 1


# ---------------------------------------------------------------------------
# A full round = one run of the whole test
# ---------------------------------------------------------------------------

class Round:
    """All the parts of a round together; the fields that the scale reads from a result (services/readiness.py)."""
    def __init__(self, results):
        self.percent = round(100 * sum(r.score for r in results) / max(1, sum(r.total for r in results)), 1)
        self.revealed = any(r.revealed for r in results)
        self.taken_at = max(r.taken_at for r in results)


def finished_rounds(results):
    """The full rounds among the results of ONE test and user, newest first."""
    rounds = {}
    for r in sorted((r for r in results if read_kind(r.test_type)), key=lambda r: r.taken_at):
        part, parts = read_kind(r.test_type)
        rounds.setdefault((r.part_round, parts), {})[part] = r
    full = [Round(list(solved.values())) for (number, parts), solved in rounds.items() if number and len(solved) == parts]
    return sorted(full, key=lambda r: r.taken_at, reverse=True)
