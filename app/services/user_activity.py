"""
app/services/user_activity.py
=============================
Admin "Users" table: when each user was last seen on the site and how long a visit lasts on average.
Source: User.last_seen (kept fresh by /ping) and the LoginEvent rows (one per sign-in; duration = last_seen_at - created_at,
kept RETENTION_DAYS), so the average covers the last RETENTION_DAYS days only.
"""
from datetime import datetime

from app.extensions import db
from app.models.login_event import LoginEvent
from app.models.user import User
from app.services.device_signals import RETENTION_DAYS
from app.services.login_history import duration_text

EMPTY = '—'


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
    if ids:
        for uid, seen in db.session.query(User.id, User.last_seen).filter(User.id.in_(ids), User.last_seen.isnot(None)):
            last[uid] = seen
        rows = db.session.query(LoginEvent.user_id, LoginEvent.created_at, LoginEvent.last_seen_at).filter(LoginEvent.user_id.in_(ids))
        for uid, created, seen in rows:
            if seen and (uid not in last or seen > last[uid]):
                last[uid] = seen
            if seen and created:
                spans.setdefault(uid, []).append(max(0, int((seen - created).total_seconds())))
    result = {}
    for uid in ids:
        seen = last.get(uid)
        values = spans.get(uid)
        result[uid] = {
            'seen_at': seen.strftime('%d.%m.%Y %H:%M') if seen else EMPTY,
            'seen_ago': ago_text(seen, now) if seen else '',
            'average': duration_text(sum(values) // len(values)) if values else EMPTY,
        }
    return result


AVERAGE_NOTE = f'Average length of a visit, last {RETENTION_DAYS} days'
