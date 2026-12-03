"""Who may open the review of a solved test (/result/<id>): only users with a plan above Free (admins always).

A Free account can solve its selected test, but the review of the answers is a feature of the paid plans: the History page shows
the shared popup instead of opening the review, and /result/<id> sends a Free user back to History with the popup.
"""


def review_locked(user):
    return bool(user) and not user.is_admin and not user.has_active_plan()
