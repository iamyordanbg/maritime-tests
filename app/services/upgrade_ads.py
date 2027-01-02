"""Upgrade ads for the free plan (the card shown on every 10th question): what each paid plan offers.

Everything shown (name, price, months, solves per test, description, features) is read from PLANS in services/plans.py - the single source of truth.
Only the marketing headlines, how often each plan is advertised and the look live in static/js/upgrade-ad.js and static/css/upgrade-ad.css.
"""
from app.services.plans import PLANS

UPGRADE_AD_PLANS = ('basic', 'plus', 'gold')


def upgrade_ad_plans():
    """The paid plans the upgrade card can offer, as plain data for the browser."""
    return [{
        'key': key,
        'name': PLANS[key]['name'],
        'price': PLANS[key]['price'],
        'currency': PLANS[key]['currency'].upper(),
        'months': PLANS[key]['months'],
        'tests': PLANS[key]['tests_quota'],
        'codes': PLANS[key].get('promo_codes'),          # Gold only: accounts in the package (a class or crew)
        'description': PLANS[key]['description'],
        'features': PLANS[key]['features'][:4],
    } for key in UPGRADE_AD_PLANS if key in PLANS]
