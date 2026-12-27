"""
app/services/user_activity.py
=============================
Admin "Users" table: when each user was last seen on the site and how long a visit lasts on average.
Source: User.last_seen (kept fresh by /ping) and the LoginEvent rows (one per sign-in, kept RETENTION_DAYS). The average is the mean ACTIVE time
of a visit (active_seconds: summed between activity pings, pauses over a few minutes are not counted), so it covers the last RETENTION_DAYS days.
Visits from before active time was measured have no active_seconds; when a user has NO measured visit at all, the average falls back to the
time from sign-in to the last activity of the browser (the "IP entry" duration) and is shown with a "~" (it also counts idle time).
Measured visits are never mixed with these estimates.
"""
from datetime import datetime

from app.extensions import db
from app.models.login_event import LoginEvent
from app.models.user import User
from app.services.device_signals import RETENTION_DAYS
from app.services.login_history import duration_text

EMPTY = '—'
APPROX = '~'


def ago_text(moment, now):
    """'just now' / '5 min ago' / '3 h ago' / '2 d ago'."""
    seconds = max(0, int((now - moment).total_seconds()))
    if seconds < 120:
        return 'just now'
    if seconds < 3600:
        return f'{seconds // 60} min ago'
    if seconds < 86400:
        return f'{seconds // 3600} h ago'
    return f'{seconds // 86400} d ago'


def activity_for(user_ids, now=None):
    """{user_id: {'seen_at': 'dd.mm.yyyy hh:mm' | '—', 'seen_ago': str, 'average': str}} for every id (UTC, like the admin clock)."""
    now = now or datetime.utcnow()
    ids = list(user_ids)
    last = {}
    spans = {}
    elapsed = {}
    if ids:
        for uid, seen in db.session.query(User.id, User.last_seen).filter(User.id.in_(ids), User.last_seen.isnot(None)):
            last[uid] = seen
        rows = db.session.query(LoginEvent.user_id, LoginEvent.active_seconds, LoginEvent.last_seen_at, LoginEvent.created_at).filter(LoginEvent.user_id.in_(ids))
        for uid, active, seen, started in rows:
            if seen and (uid not in last or seen > last[uid]):
                last[uid] = seen
            if active is not None:
                spans.setdefault(uid, []).append(max(0, int(active)))
            elif seen and started:
                elapsed.setdefault(uid, []).append(max(0, int((seen - started).total_seconds())))
    result = {}
    for uid in ids:
        seen = last.get(uid)
        values = spans.get(uid)
        estimated = not values and bool(elapsed.get(uid))
        values = values or elapsed.get(uid)
        result[uid] = {
            'seen_at': seen.strftime('%d.%m.%Y %H:%M') if seen else EMPTY,
            'seen_ago': ago_text(seen, now) if seen else '',
            'average': (APPROX if estimated else '') + duration_text(sum(values) // len(values)) if values else EMPTY,
        }
    return result


AVERAGE_NOTE = (f'Average active time of a visit, last {RETENTION_DAYS} days. '
                f'{APPROX} = estimate (sign-in to last activity) for visits before active time was measured')
