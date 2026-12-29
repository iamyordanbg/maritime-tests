"""
app/services/readiness.py
=========================
The scale with the pass mark in the Windows program: how ready the user is for the exam.
Home shows it for every test, from its last runs; the user chooses how many (READY_CHOICES, js/program.js keeps the choice).
Mistakes and All Mistakes do not count: they ask only what was wrong before, so they say nothing about the whole test.
The same rules without internet: desktop/src/core/exam.js scalesOf().
"""
from app.services.results import PASS_PERCENT

LOW_PERCENT = 70          # under it the scale is red, from it yellow, from PASS_PERCENT green
READY_CHOICES = (5, 10, 15, 0)          # the last ... runs, 0 = all; the first one until the user chooses
READY_TYPES = ('test', 'mix', 'simulator')


def scale_of(results, last):
    """{'percent', 'level'} of the `last` runs, 0 = all (results: newest first). None when nothing counts."""
    counted = [r.percent for r in results if r.test_type in READY_TYPES][:last or None]
    if not counted:
        return None
    percent = round(sum(counted) / len(counted))
    return {'percent': percent, 'level': 'ok' if percent >= PASS_PERCENT else 'low' if percent < LOW_PERCENT else 'mid'}


def scales_of(results):
    """[{'runs', 'scale'}] - one for every choice, so that changing it needs no request."""
    return [{'runs': n, 'scale': scale_of(results, n)} for n in READY_CHOICES]
