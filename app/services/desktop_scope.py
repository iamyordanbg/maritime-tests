"""
app/services/desktop_scope.py
=============================
What of the account belongs in the Windows program: only what can be solved without internet. A plan or code without offline
solving (a Custom promo without that box, the Free plan) is shown only on the website.

scope_for_request(user) -> ProgramScope in the window of the program, None on the website (None = show everything).
"""
from datetime import datetime

from flask import session

from app.models.promo_grant import PromoGrant
from app.services.department_access import covers, offline_ids
from app.utils.grant_cache import fetch_all_grants


class ProgramScope:
    def __init__(self, user):
        from app.services.desktop import grant_offline
        self.accepts = grant_offline
        self.grants = [g for kind in fetch_all_grants(user.id) for g in kind]

    def active_test_ids(self):
        now = datetime.utcnow()
        return {t for g in self.grants if g.expires_at > now and self.accepts(g) for t in offline_ids(g)}

    def shows_test(self, test_id):
        """A test that some plan or code with offline solving has or had (for All Mistakes after the plan ended)."""
        return any(covers(g, test_id) for g in self.grants if self.accepts(g))

    def shows_result(self, result):
        """Hidden only when a code without offline solving gave the test at that time and nothing with offline solving did."""
        covering = [g for g in self.grants if covers(g, result.test_id) and g.activated_at <= result.taken_at <= g.expires_at]
        return not any(isinstance(g, PromoGrant) and not self.accepts(g) for g in covering) or any(self.accepts(g) for g in covering)


def is_program():
    """True in the window of the Windows program (services/desktop_site.py), False in a browser."""
    return bool(session.get('desktop_device'))


def scope_for_request(user):
    return ProgramScope(user) if is_program() else None
