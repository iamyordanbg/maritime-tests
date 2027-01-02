"""
app/services/results.py
=======================
Scoring and saving of a finished test, shared by the website (routes/tests.py) and the Windows program's sync
(services/desktop.py) so the pass mark and the counters can never differ between the two.
"""
import json
from datetime import datetime

from app.extensions import db
from app.models.result import TestResult

PASS_PERCENT = 90          # the pass mark


def score_answers(questions, answers, test_type):
    """(score, total, percent, passed) for the given questions and {question_id: selected option index}."""
    score = 0
    for q in questions:
        selected = answers.get(str(q['id']))
        if selected is not None:
            try:
                if q['options'][int(selected)]['isCorrect']:
                    score += 1
            except (IndexError, KeyError):
                pass
    total = len(questions)
    percent = round((score / total) * 100, 1) if total > 0 else 0
    wrong = total - score
    if test_type == 'simulator':
        passed = (wrong <= round(total * 0.10)) or (percent >= PASS_PERCENT)
    else:
        passed = percent >= PASS_PERCENT
    return score, total, percent, passed


def save_result(user, test_id, answers, test_type, question_ids, duration, score, total, percent, passed,
                owning_grant=None, skip_quota=False, taken_at=None, revealed=False, part_round=None):
    """Adds the TestResult (not committed) with the permanent per-user number, and moves the right counter."""
    user.lifetime_test_count = (user.lifetime_test_count or 0) + 1
    result = TestResult(
        user_id=user.id, test_id=test_id,
        score=score, total=total, percent=percent, passed=passed,
        answers_json=json.dumps(answers), test_type=test_type, duration=duration,
        question_ids_json=json.dumps(question_ids), user_seq=user.lifetime_test_count, revealed=revealed,
    )
    if taken_at is not None:
        result.taken_at = taken_at
    db.session.add(result)
    from app.services.test_split import note_solved
    note_solved(result, part_round)
    from app.services.test_progress import drop
    drop(user.id, test_id, test_type, until=taken_at)          # the same test is not unfinished any more

    if user.is_active and not (user.is_admin or skip_quota):
        if owning_grant:
            owning_grant.tests_used = (owning_grant.tests_used or 0) + 1
        else:
            if user.tests_used is None:
                user.tests_used = 0
            user.tests_used += 1

    # Free plan simulator: 1 per day, spent at the real submit
    if not user.is_admin and test_type == 'simulator' and not user.has_active_plan():
        user.library_last_simulator_at = datetime.utcnow()
    return result
