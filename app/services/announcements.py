"""
Messages from the administrator to all users. A user sees those sent after the account was created.
"""
from sqlalchemy import func

from app.extensions import db
from app.models.announcement import Announcement, AnnouncementRead

TITLE_MAX = 120
BODY_MAX = 1000
LIST_LIMIT = 30


def create(title, body):
    """Returns the new announcement, or None when a field is empty or too long."""
    title, body = (title or '').strip(), (body or '').strip()
    if not title or not body or len(title) > TITLE_MAX or len(body) > BODY_MAX:
        return None
    a = Announcement(title=title, body=body)
    db.session.add(a)
    db.session.commit()
    return a


def delete(announcement_id):
    AnnouncementRead.query.filter_by(announcement_id=announcement_id).delete()
    Announcement.query.filter_by(id=announcement_id).delete()
    db.session.commit()


def all_with_read_counts():
    counts = dict(db.session.query(AnnouncementRead.announcement_id, func.count())
                  .group_by(AnnouncementRead.announcement_id).all())
    return [(a, counts.get(a.id, 0)) for a in Announcement.query.order_by(Announcement.created_at.desc()).all()]


def _visible(user):
    q = Announcement.query
    if user.created_at:
        q = q.filter(Announcement.created_at >= user.created_at)
    return q


def _read_ids(user):
    return {r.announcement_id for r in AnnouncementRead.query.filter_by(user_id=user.id).all()}


def list_for(user):
    """[(announcement, is_read)], newest first."""
    read = _read_ids(user)
    rows = _visible(user).order_by(Announcement.created_at.desc()).limit(LIST_LIMIT).all()
    return [(a, a.id in read) for a in rows]


def unread_count(user):
    return sum(1 for _, is_read in list_for(user) if not is_read)


def mark_read(user, announcement_id=None):
    """One announcement, or every one the user can see."""
    read = _read_ids(user)
    q = _visible(user)
    if announcement_id is not None:
        q = q.filter(Announcement.id == announcement_id)
    for a in q.all():
        if a.id not in read:
            db.session.add(AnnouncementRead(user_id=user.id, announcement_id=a.id))
    db.session.commit()
