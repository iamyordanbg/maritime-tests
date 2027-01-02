"""
app/services/plan_state.py
==========================
What the window with the plans may offer to this user (templates/billing/_plan_cards.html), and the same rule at the checkout (routes/billing.py):
one plan at a time - with an active plan only a higher one can be bought. The older purchases and the Custom codes do not count: they run out
on their own terms. Gold is always for sale: it is accounts for other people.
"""
from flask import session

from app.extensions import db
from app.models.user import User
from app.services.department_access import active_doors
from app.services.plans import PLANS, PLAN_RANK


def plan_state(user):
    """{'own': 'basic' / 'plus' / 'gold' / 'free' / None, 'until': '30.06.2027' / None, 'buy': {plan: bool}, 'closes': name of the plan that ends}"""
    if not user or user.is_admin:
        return {'own': None, 'until': None, 'buy': dict.fromkeys(PLANS, True), 'closes': None}
    doors = active_doors(user)
    if not doors:
        return {'own': None if user.has_active_plan() else 'free', 'until': None, 'buy': dict.fromkeys(PLANS, True), 'closes': None}
    door = max(doors, key=lambda g: (PLAN_RANK[getattr(g, 'plan', 'gold')], g.expires_at))
    own = getattr(door, 'plan', 'gold')
    return {'own': own, 'until': door.expires_at.strftime('%d.%m.%Y'), 'closes': PLANS[own]['name'],
            'buy': {key: key == 'gold' or PLAN_RANK[key] > PLAN_RANK[own] for key in PLANS}}


def my_plan_state():
    """For the templates: of the signed-in user, or of a guest."""
    return plan_state(db.session.get(User, session['user_id']) if session.get('user_id') else None)
