from datetime import datetime

from ..extensions import db


class LoginEvent(db.Model):
    """One sign-in (or IP change of a signed-in browser). Feeds the sign-in history; pruned after RETENTION_DAYS."""
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    device_id  = db.Column(db.String(64), nullable=False)      # random id kept in the browser's 'did' cookie
    slot       = db.Column(db.String(10), default='')          # 'phone' / 'computer'
    ip         = db.Column(db.String(64), default='')
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    last_seen_at = db.Column(db.DateTime, nullable=True)       # last activity of that browser (/ping); duration = last_seen_at - created_at
    active_seconds = db.Column(db.Integer, nullable=True)      # time really spent working in this sign-in (summed between activity pings); NULL = entry from before this was measured
    active_at = db.Column(db.DateTime, nullable=True)          # the last activity ping that was counted
