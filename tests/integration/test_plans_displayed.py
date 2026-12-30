"""
tests/integration/test_plans_displayed.py
=========================================
Реалните стойности на плановете, по които се плаща сега (app/services/plans.py). Показваните нови планове: test_plans_window.py.
"""
import pytest
from app.services.plans import PLANS, FREE_PLAN, TESTING_MODE


@pytest.mark.skipif(TESTING_MODE, reason="TESTING_MODE shrinks the plans; the real numbers are checked only when it is off")
def test_real_numbers():
    assert FREE_PLAN['days'] == 30 and FREE_PLAN['tests_quota'] == 30 and FREE_PLAN['simulator_per_day'] == 1
    assert PLANS['basic']['days'] == 7 and PLANS['basic']['tests_quota'] == 30
    assert PLANS['basic']['display']['access'] == '7 days' and PLANS['basic']['display']['tests'] == '30'
