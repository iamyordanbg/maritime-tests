"""Симулаторът покрива целия тест: нови въпроси при всяко зареждане, докато има невиждани; после кръгът започва отначало."""
import json
import random
import re
from collections import Counter
from app.models.test import Test
from app.models.result import TestResult
from app.services.plans import simulator_for
from app.services.simulator_pick import pick_questions, seen_counts


def _qs(n):
    return [{"id": i, "question": f"Q{i}", "options": [{"letter": "a", "text": "A", "isCorrect": True},
                                                       {"letter": "b", "text": "B", "isCorrect": False}]} for i in range(1, n + 1)]


def test_pick_prefers_unseen_and_balances_rounds():
    qs, rng, counts = _qs(200), random.Random(1), Counter()
    for _ in range(10):                       # 10 x 60 = 600 избора върху 200 въпроса => всеки точно по 3 пъти
        chosen = pick_questions(qs, 60, counts, rng)
        assert len({q['id'] for q in chosen}) == 60
        counts.update(str(q['id']) for q in chosen)
    assert set(counts.values()) == {3} and len(counts) == 200


def test_first_three_runs_never_repeat_when_bank_has_enough():
    qs, rng, counts, seen = _qs(200), random.Random(2), Counter(), set()
    for _ in range(3):
        ids = {q['id'] for q in pick_questions(qs, 60, counts, rng)}
        assert not (ids & seen)
        seen |= ids; counts.update(str(i) for i in ids)
    left = pick_questions(qs, 60, counts, rng)       # 4-ти път: първо останалите 20 невиждани
    assert {q['id'] for q in left} >= set(range(1, 201)) - seen and len(left) == 60


def test_small_bank_returns_everything():
    assert len(pick_questions(_qs(20), 60, {}, random.Random(3))) == 20


def _ids(html):
    m = re.search(r'questions: (\[.*?\]),\s*isFreePlanJs', html, re.S)
    return [q['id'] for q in json.loads(m.group(1))]


def test_logged_in_simulator_serves_new_questions_after_each_submitted_run(db, admin_user, app):
    t = Test(title="Cov", level="Rating Level", category="deck", questions_json=json.dumps(_qs(100)), question_count=100)
    db.session.add(t); db.session.commit()
    try:
        c = app.test_client()
        with c.session_transaction() as s:
            s['user_id'] = admin_user.id; s['is_admin'] = True
        n = simulator_for('Rating Level')['questions']                      # 45
        first = _ids(c.get(f'/test/{t.id}/simulator').get_data(as_text=True))
        assert len(first) == len(set(first)) == n
        db.session.add(TestResult(user_id=admin_user.id, test_id=t.id, test_type='simulator',
                                  question_ids_json=json.dumps(first)))
        db.session.commit()
        assert set(seen_counts(admin_user.id, t.id)) == {str(i) for i in first}
        second = _ids(c.get(f'/test/{t.id}/simulator').get_data(as_text=True))
        assert not (set(first) & set(second)) and len(second) == n          # 100 въпроса: 45 нови, без повторение
        db.session.add(TestResult(user_id=admin_user.id, test_id=t.id, test_type='simulator',
                                  question_ids_json=json.dumps(second)))
        db.session.commit()
        third = _ids(c.get(f'/test/{t.id}/simulator').get_data(as_text=True))
        assert set(range(1, 101)) - set(first) - set(second) <= set(third)  # първо оставащите 10, после най-рано виждани
    finally:
        TestResult.query.filter_by(test_id=t.id).delete()
        db.session.delete(t); db.session.commit()


def test_other_modes_do_not_affect_simulator_history(db, admin_user):
    t = Test(title="Cov2", level="Operational Level", category="deck", questions_json=json.dumps(_qs(10)), question_count=10)
    db.session.add(t); db.session.commit()
    try:
        db.session.add(TestResult(user_id=admin_user.id, test_id=t.id, test_type='test', question_ids_json=json.dumps([1, 2, 3])))
        db.session.commit()
        assert not seen_counts(admin_user.id, t.id)
    finally:
        TestResult.query.filter_by(test_id=t.id).delete()
        db.session.delete(t); db.session.commit()


def test_pick_is_spread_over_the_whole_test_no_big_group_skipped():
    qs = _qs(200)
    for seed in range(30):
        chosen = pick_questions(qs, 60, Counter(), random.Random(seed))
        blocks = Counter((q['id'] - 1) // 20 for q in chosen)                # 10 блока по 20 въпроса във файла
        assert len(blocks) == 10 and all(5 <= c <= 7 for c in blocks.values())


def test_when_everything_was_seen_it_repeats_evenly_and_still_spread():
    qs, rng, counts = _qs(100), random.Random(5), Counter()
    for _ in range(4):                                                      # 4 x 45 = 180 избора върху 100 въпроса
        chosen = pick_questions(qs, 45, counts, rng)
        assert len({q['id'] for q in chosen}) == 45
        counts.update(str(q['id']) for q in chosen)
    assert set(counts.values()) <= {1, 2} and len(counts) == 100          # без въпрос, прескочен, и никой над 2 пъти
    last = pick_questions(qs, 45, counts, rng)
    blocks = Counter((q['id'] - 1) // 20 for q in last)
    assert len(blocks) == 5 and all(6 <= c <= 12 for c in blocks.values())
