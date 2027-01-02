"""
tests/integration/test_plans_displayed.py
=========================================
Стойностите на плановете (app/services/plans.py). Показването им: test_plans_window.py.
"""
from app.services.plans import PLANS, FREE_PLAN


def test_real_numbers():
    assert FREE_PLAN['days'] == 30 and FREE_PLAN['tests_quota'] == 30 and FREE_PLAN['simulator_per_day'] == 1
    keys = ('price', 'months', 'tests_quota', 'offline_tests')
    assert [tuple(PLANS[p][k] for k in keys) for p in ('basic', 'plus', 'gold')] == [(19.9, 1, 100, 6), (49.9, 6, None, None), (299.9, 9, None, None)]
    assert PLANS['gold']['promo_codes'] == 10 and PLANS['gold']['activation_months'] == 12
