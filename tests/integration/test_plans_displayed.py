"""
tests/integration/test_plans_displayed.py
=========================================
Планове: landing страницата и страницата за ъпгрейд четат числата от app/services/plans.py (единствен източник на истина),
не от твърдо написан текст. Реални стойности: Free 30 дни; Basic 7 дни и 30 теста.
"""
import re
import pytest
from app.services.plans import PLANS, FREE_PLAN, TESTING_MODE


def _cell(html, plan, row):
    m = re.search(rf'cmp-c-{plan} cmp-row-{row}"[^>]*>([^<]*)<', html)
    assert m, (plan, row)
    return m.group(1).strip()


def test_landing_shows_the_values_of_plans_py(client):
    html = client.get('/').get_data(as_text=True)
    assert _cell(html, 'free', 'access') == f"{FREE_PLAN['days']} days"
    assert _cell(html, 'free', 'tests') == f"{FREE_PLAN['tests_quota']} (Simulator)"
    assert f"<span>Tests</span><b>{FREE_PLAN['tests_quota']} (Simulator)</b>" in html
    assert _cell(html, 'basic', 'access') == f"{PLANS['basic']['days']} days"
    assert _cell(html, 'basic', 'tests') == str(PLANS['basic']['tests_quota'])
    assert _cell(html, 'plus', 'access') == f"{PLANS['plus']['days']} days"
    assert _cell(html, 'plus', 'tests') == str(PLANS['plus']['tests_quota'])
    assert _cell(html, 'gold', 'access') == f"{PLANS['gold']['valid_days_per_code']} days (per code)"
    assert _cell(html, 'gold', 'tests') == f"{PLANS['gold']['tests_quota']} / code"
    # the phone cards (mrow) show the same numbers
    assert f"<span>Tests</span><b>{PLANS['basic']['tests_quota']}</b>" in html
    assert f"<span>Access</span><b>{PLANS['basic']['days']} days</b>" in html


def test_upgrade_page_shows_the_values_of_plans_py(client):
    html = client.get('/billing/plans').get_data(as_text=True)
    assert f"{PLANS['basic']['days']} days" in html
    assert f"{PLANS['basic']['tests_quota']} / test" in html
    assert f"{PLANS['plus']['tests_quota']} / test" in html


@pytest.mark.skipif(TESTING_MODE, reason="TESTING_MODE shrinks the plans; the real numbers are checked only when it is off")
def test_real_numbers():
    assert FREE_PLAN['days'] == 30 and FREE_PLAN['tests_quota'] == 30 and FREE_PLAN['simulator_per_day'] == 1
    assert PLANS['basic']['days'] == 7 and PLANS['basic']['tests_quota'] == 30
    assert PLANS['basic']['display']['access'] == '7 days' and PLANS['basic']['display']['tests'] == '30'
