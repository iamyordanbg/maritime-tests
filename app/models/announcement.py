from ..extensions import db
from datetime import datetime


class Announcement(db.Model):
    """A message from the administrator to all users (shown in the Notifications pop-up)."""
    __tablename__ = 'announcement'
    id         = db.Column(db.Integer, primary_key=True)
    title      = db.Column(db.String(120), nullable=False)
    body       = db.Column(db.String(1000), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class AnnouncementRead(db.Model):
    """One row per user who has opened (or marked as read) an announcement."""
    __tablename__ = 'announcement_read'
    user_id         = db.Column(db.Integer, db.ForeignKey('user.id'), primary_key=True)
    announcement_id = db.Column(db.Integer, db.ForeignKey('announcement.id'), primary_key=True)
