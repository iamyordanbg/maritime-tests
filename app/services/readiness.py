"""
app/services/readiness.py
=========================
The scale with the pass mark in the Windows program: how ready the user is for the exam.
Home shows it for every test (its last READY_RUNS runs), History for everything solved.
Mistakes and All Mistakes do not count: they ask only what was wrong before, so they say nothing about the whole test.
The same rules without internet: desktop/src/core/exam.js scaleOf().
"""
from app.services.results import PASS_PERCENT

LOW_PERCENT = 70          # under it the scale is red, from it yellow, from PASS_PERCENT green
READY_RUNS = 5
READY_TYPES = ('test', 'mix', 'simulator')


def scale_of(results, last=None):
    """{'percent', 'level'} of the results (newest first), of the `last` ones only when given. None when nothing counts."""
    counted = [r.percent for r in results if r.test_type in READY_TYPES][:last]
    if not counted:
        return None
    percent = round(sum(counted) / len(counted))
    return {'percent': percent, 'level': 'ok' if percent >= PASS_PERCENT else 'low' if percent < LOW_PERCENT else 'mid'}
