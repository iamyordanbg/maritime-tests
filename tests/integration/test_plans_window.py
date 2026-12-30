"""The window with the plans: the numbers come from services/plans.py, nothing is sold before the logic of the new plans exists."""
import re

import pytest

from app.services.plan_cards import money
from app.services.plans import FREE_PLAN, NEW_PLANS


def page(client, lang='en'):
    client.set_cookie('landing_lang', lang)
    res = client.get('/billing/plans')
    assert res.status_code == 200
    return res.get_data(as_text=True)


def card(html, key):
    return re.split(f'pl-plan--{key}[ "]', html)[1].split('</article>')[0]


@pytest.mark.parametrize('lang', ['bg', 'en'])
def test_every_plan_shows_its_price_and_price_per_month(client, lang):
    html = page(client, lang)
    for key, p in NEW_PLANS.items():
        block = card(html, key)
        assert money(p['price'], lang) in block
        assert money(round(p['price'] / p['months'] / p['people'], 2), lang) in block
        assert f"</i><b>{p['months']}</b>" in block
    assert f"</i><b>{FREE_PLAN['days']}</b>" in card(html, 'free')


def test_the_agreed_numbers(client):
    html = page(client, 'bg')
    assert '19,90 €' in card(html, 'basic') and 'Лимит: 100 решавания на тест' in card(html, 'basic') and 'до 6 теста' in card(html, 'basic')
    assert '8,32 €' in card(html, 'plus') and '−58%' in card(html, 'plus') and 'Без лимит на решаванията' in card(html, 'plus')
    assert '3,33 €' in card(html, 'gold') and '9 месеца за всеки акаунт' in card(html, 'gold') and 'Валидност: 12 м. за активация' in card(html, 'gold') and '10 акаунта за 10 човека' in card(html, 'gold') and '299,90 €' in card(html, 'gold')
    assert 'С реклами' in card(html, 'free') and all('Без реклами' in card(html, k) for k in NEW_PLANS)
    assert html.count('pl-plan--plus is-open') == 1 and html.count(' is-open"') == 1          # phones: the recommended one is open at once
    assert html.count('−58%') == 2          # the ticket and the open card of Plus only


def test_choose_does_not_lead_to_a_payment(client):
    html = page(client)
    assert 'checkoutFromModal' not in html and '/billing/checkout' not in html
    assert len(re.findall('newPlanNotice', html)) == len(NEW_PLANS)


@pytest.mark.parametrize('url,lang', [('/', 'bg'), ('/en', 'en')])
def test_the_public_page_shows_the_same_plans(client, url, lang):
    html = client.get(url).get_data(as_text=True)
    for key, p in NEW_PLANS.items():
        assert money(p['price'], lang) in card(html, key) and money(round(p['price'] / p['months'] / p['people'], 2), lang) in card(html, key)
    assert 'openRegisterModal' in card(html, 'free')                      # a guest registers from "Start"
    assert '/billing/checkout' not in html and 'cmp-' not in html and 'name="code"' not in html
    assert len(re.findall('newPlanNotice', html)) == len(NEW_PLANS)


def test_premium_code_form_is_kept(client):
    form = page(client).split('class="pl-redeem"')[1].split('</form>')[0]
    assert 'name="code"' in form and 'method="get"' in form


def test_cards_have_their_files(client):
    names = set(re.findall(r'img/pay/([a-z-]+)\.svg', page(client)))
    assert len(names) == 12
    for n in names:
        assert client.get(f'/static/img/pay/{n}.svg').status_code == 200


def test_money():
    assert money(19.9, 'bg') == '19,90 €' and money(19.9, 'en') == '€19.90' and money(299.0, 'bg') == '299 €'
