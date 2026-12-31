"""Activation of a Gold / Custom promo code, in two steps that survive a closed page.

1. start_code_activation(): the moment a valid code is accepted the account gets its grant (an empty one: no test yet), the code's usage is
   counted and the plan is set. The dashboard then shows an empty card with the code's ID and "Choose a test" until a test is picked.
2. fill_code_grant(): the test(s) picked in the Library go into that grant (a grant that is missing - e.g. a flow started before this
   change - is created first).
One place for what used to be copied in three routes (activate/confirm, library select, library gold-finish).
"""
import json
from datetime import datetime, timedelta

from app.extensions import db
from app.models.gold_grant import GoldGrant
from app.models.promo import PromoCode
from app.models.promo_grant import PromoGrant
from app.services.department_access import is_door


def pending_code_grant(user_id, code):
    """The user's grant made from this code (a code is used once per account), or None."""
    if not code:
        return None
    for M in (PromoGrant, GoldGrant):
        g = M.query.filter_by(user_id=user_id, promo_code=code).order_by(M.activated_at.desc()).first()
        if g:
            return g
    return None


def open_code_grant(user_id, promo):
    """The account's grant of this code while its test picks are not finished (no test yet, or fewer than the code allows), else None."""
    from app.services.plans import promo_topics_allowed
    g = pending_code_grant(user_id, promo.code)
    if g and not is_door(g) and len(g.test_id_list()) < max(1, promo_topics_allowed(promo)):
        return g
    return None


def flow_promo(user_id, code):
    """The promo of a running activation flow: a code the account already started stays usable for the test picks even though its usage was
    counted at the start (a 1-person code is then "used"); once all picks are made it is a normal, used code again."""
    from app.routes.activate import _get_valid_promo
    promo = PromoCode.query.filter_by(code=(code or '').strip().upper()).first() if code else None
    if promo and promo.is_active and not promo.revoked_at and open_code_grant(user_id, promo):
        return promo
    return _get_valid_promo(code)


def start_code_activation(user, promo, now=None):
    """Create the empty grant of the code for the account, count the usage, set the plan. The caller commits."""
    from app.services.all_mistakes import apply_promo_flags
    from app.services.plans import gold_code_terms, promo_grace_days, custom_limit_reached
    from app.utils.grant_cache import invalidate_cached_grants
    now = now or datetime.utcnow()
    duration_days, quota = gold_code_terms(promo)
    new_expires = now + timedelta(days=duration_days)
    Model = PromoGrant if promo.is_custom else GoldGrant
    grant = Model(
        user_id=user.id, department=(promo.department_restriction or None), level=None, test_ids='[]',
        quota=quota, tests_used=0, activated_at=now, expires_at=new_expires,
        grace_until=new_expires + timedelta(days=promo_grace_days(promo)), promo_code=promo.code,
    )
    if Model is GoldGrant:          # opens a whole department; the first test picked in the Library decides which one
        grant.by_department = True
    apply_promo_flags(grant, promo)
    db.session.add(grant)
    invalidate_cached_grants(user.id)

    user.plan = 'gold'
    user.is_active = True
    if not user.plan_expires_at or new_expires > user.plan_expires_at:
        user.plan_expires_at = new_expires
        user.plan_grace_until = grant.grace_until
    user.plan_activated_at = user.plan_activated_at or now

    # Usage tracking depends on usage_limit_type: a Custom/Multiple code stays open for other accounts.
    promo.used_count = (promo.used_count or 0) + 1
    limit_type = promo.usage_limit_type or 'single'
    if limit_type == 'single' or (limit_type == 'custom' and custom_limit_reached(promo, promo.used_count)):
        promo.is_used = True
    promo.used_by = user.email
    promo.used_at = now
    promo.activated_at = now
    return grant


def fill_code_grant(user, promo, test_ids, department, level, now=None):
    """Put the picked test(s) into the code's grant (created first if the account has none yet). The caller commits."""
    from app.utils.grant_cache import invalidate_cached_grants
    now = now or datetime.utcnow()
    grant = open_code_grant(user.id, promo) or start_code_activation(user, promo, now)
    grant.test_ids = json.dumps(list(test_ids))
    grant.department = department
    grant.level = level
    promo.department = department
    promo.level = level
    promo.selected_test_ids = json.dumps(list(test_ids))
    invalidate_cached_grants(user.id)
    return grant
