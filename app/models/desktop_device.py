"""
app/models/desktop_device.py
============================
The Windows program (desktop/) is linked to an account WITHOUT a password: the signed-in user asks the website for a
short one-time code (DesktopPairing), types it in the program, and the program receives a long random device token
(DesktopDevice). Only hashes of the code and the token are stored. DesktopResult remembers which offline results were
already imported, so a retried sync never creates a result twice.
"""
from datetime import datetime

from ..extensions import db


class DesktopDevice(db.Model):
    __tablename__ = 'desktop_device'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    token_hash = db.Column(db.String(64), nullable=False, unique=True)   # sha256 of the device token
    label = db.Column(db.String(80), nullable=False)                     # e.g. the computer name, shown in the website
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    last_seen_at = db.Column(db.DateTime, nullable=True)
    revoked_at = db.Column(db.DateTime, nullable=True)

    def is_active(self):
        return self.revoked_at is None


class DesktopPairing(db.Model):
    __tablename__ = 'desktop_pairing'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    code_hash = db.Column(db.String(64), nullable=False, unique=True)    # hmac of the one-time code
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)


class DesktopResult(db.Model):
    __tablename__ = 'desktop_result'

    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.Integer, db.ForeignKey('desktop_device.id'), nullable=False, index=True)
    client_id = db.Column(db.String(64), nullable=False)                 # id made by the program for one finished test
    result_id = db.Column(db.Integer, db.ForeignKey('test_result.id'), nullable=True)   # NULL = was refused (kept so a retry gets the same answer)
    status = db.Column(db.String(20), nullable=False)                    # saved / quota_exceeded / no_access
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (db.UniqueConstraint('device_id', 'client_id', name='uq_desktop_result_client'),)
