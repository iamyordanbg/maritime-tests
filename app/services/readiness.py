"""
app/services/readiness.py
=========================
The scale with the pass mark: how ready the user is for the exam.
Home shows it for every test, from its last READY_RUNS runs.
Mistakes and All Mistakes do not count: they ask only what was wrong before, so they say nothing about the whole test.
A run in which the correct answers were shown while solving (setting "Correct answer") does not count either.
The same rules without internet: desktop/src/core/exam.js scaleOf().
"""
from app.services.results import PASS_PERCENT

LOW_PERCENT = 70          # under it the scale is red, from it yellow, from PASS_PERCENT green
READY_RUNS = 5
READY_TYPES = ('test', 'mix', 'simulator')


def scale_of(results):
    """{'percent', 'level'} of the last runs (results: newest first). None when nothing counts."""
    counted = [r.percent for r in results if r.test_type in READY_TYPES and not r.revealed][:READY_RUNS]
    if not counted:
        return None
    percent = round(sum(counted) / len(counted))
    return {'percent': percent, 'level': 'ok' if percent >= PASS_PERCENT else 'low' if percent < LOW_PERCENT else 'mid'}
