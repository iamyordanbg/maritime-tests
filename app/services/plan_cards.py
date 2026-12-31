"""
app/services/plan_cards.py
==========================
What the window with the plans shows (templates/billing/plans.html). The numbers are only in services/plans.py; the price for a month, the
saving and the length of the bars are worked out from them.
"""
from app.services.i18n import current_lang
from app.services.plans import FREE_PLAN, PLANS


def money(value, lang):
    """19.9 -> '19,90 €' (bg) / '€19.90' (en); whole amounts without decimals."""
    text = f'{value:.0f}' if value == int(value) else f'{value:.2f}'
    return f"{text.replace('.', ',')} €" if lang == 'bg' else f'€{text}'


def shown_plans():
    """Free and the paid plans, in the order of the window."""
    lang = current_lang()
    people = {key: p['promo_codes'] or 1 for key, p in PLANS.items()}
    monthly = {key: p['price'] / p['months'] / people[key] for key, p in PLANS.items()}
    dearest = max(monthly.values())
    cards = [{'key': 'free', 'name': 'Free', 'days': FREE_PLAN['days'], 'months': None, 'people': 1, 'total': money(0, lang), 'monthly': money(0, lang),
              'bar': 0, 'saving': None, 'solves': FREE_PLAN['tests_quota'], 'simulators': FREE_PLAN['simulator_per_day']}]
    for key, p in PLANS.items():
        cards.append({'key': key, 'name': p['name'], 'days': None, 'months': p['months'], 'people': people[key], 'total': money(p['price'], lang),
                      'monthly': money(round(monthly[key], 2), lang), 'bar': round(100 * monthly[key] / dearest),
                      'saving': round(100 - 100 * monthly[key] / dearest) if key == 'plus' else None,          # the one that is recommended
                      'solves': p['tests_quota'], 'offline': p['offline_tests'], 'activation': p.get('activation_months')})
    return cards
