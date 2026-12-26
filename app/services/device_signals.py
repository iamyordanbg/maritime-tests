"""
app/services/device_signals.py
==============================
Sign-in recording. Every login (and every IP change of a signed-in browser, seen by /ping) is stored as a LoginEvent
with the IP address and the device type; /ping also keeps the last activity of the browser fresh, which gives the
duration. The rows feed the sign-in history (services/login_history.py) and are pruned after RETENTION_DAYS.
A device = the 'did' cookie of a browser.
"""
import secrets
from datetime import datetime, timedelta

from flask import request, session

from app.extensions import db
from app.models.login_event import LoginEvent
from app.models.user import User
from app.services.turnstile import client_ip

RETENTION_DAYS = 30
COOKIE_NAME = 'did'
NEW_ID_KEY = 'maradtest.new_device_id'
COOKIE_MAX_AGE = 60 * 60 * 24 * 365


# ---------- device id cookie ----------
def device_id():
    """The id of this browser; a new one is generated (and set by set_device_cookie) when it has none."""
    existing = request.cookies.get(COOKIE_NAME)
    if existing:
        return existing[:64]
    # kept on the request itself (not flask.g) so it can never leak into another request
    return request.environ.setdefault(NEW_ID_KEY, secrets.token_hex(16))


def set_device_cookie(response):
    """after_request: persist a freshly generated device id."""
    new_id = request.environ.get(NEW_ID_KEY)
    if new_id:
        response.set_cookie(COOKIE_NAME, new_id, max_age=COOKIE_MAX_AGE, httponly=True, samesite='Lax',
                            secure=request.is_secure)
    return response


# ---------- recording ----------
def record_login(user, slot):
    """Store this sign-in. Never raises: bookkeeping must not break a login."""
    ip = client_ip()
    session['ip'] = ip
    _record(user, slot, ip)


def note_ip_change(active=False):
    """Called by /ping: keeps this browser's last activity fresh and records a new entry when its IP changed.
    active = the person really did something since the previous ping (the page sends /ping?active=1)."""
    user_id = session.get('user_id')
    if not user_id:
        return
    _touch_event(user_id, active)
    ip = client_ip()
    known = session.get('ip')
    session['ip'] = ip
    if known is None or known == ip:   # legacy session without a stored IP, or nothing changed
        return
    user = db.session.get(User, user_id)
    if user:
        _record(user, session.get('slot') or '', ip)


ACTIVE_GAP_SECONDS = 300   # two activity pings further apart than this (the page pings every 4 min) mean the person left: that time is not counted


def _touch_event(user_id, active=False):
    """Mark the current sign-in entry of this browser (and the account's "last seen") as active now. Never raises.
    Real activity (active=True) also adds the time since the previous counted activity to the entry's active_seconds."""
    event_id = session.get('event_id')
    try:
        now = datetime.utcnow()
        User.query.filter_by(id=user_id).update({'last_seen': now})
        if event_id:
            values = {'last_seen_at': now}
            if active:
                event = db.session.get(LoginEvent, event_id)
                if event and event.active_seconds is not None and event.active_at:
                    gap = int((now - event.active_at).total_seconds())
                    if 0 < gap <= ACTIVE_GAP_SECONDS:
                        values['active_seconds'] = event.active_seconds + gap
                    values['active_at'] = now
            LoginEvent.query.filter_by(id=event_id).update(values)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        print(f'device_signals: could not update last activity: {e}')


def _prune():
    LoginEvent.query.filter(LoginEvent.created_at < datetime.utcnow() - timedelta(days=RETENTION_DAYS)).delete()


def _record(user, slot, ip):
    try:
        now = datetime.utcnow()
        event = LoginEvent(user_id=user.id, device_id=device_id(), slot=slot, ip=ip, last_seen_at=now, active_seconds=0, active_at=now)
        user.last_seen = now
        db.session.add(event)
        _prune()
        db.session.commit()
        session['event_id'] = event.id   # this browser's current entry: /ping keeps its last_seen_at fresh
    except Exception as e:
        db.session.rollback()
        print(f'device_signals: could not record event: {e}')
