"""
app/services/desktop_devices.py
===============================
The rules "one account = one computer" of the Windows program (numbers: plans.DESKTOP_RULES).

* The program sends a hash of the hardware id. The same computer may be linked again as often as needed (Windows installed
  again, logged out and in); another computer is a MOVE.
* A move blocks the old computer for this account for good. A plan includes a fixed number of moves; more are given by an admin.
* A blocked computer that still calls the server is locked there and reported to the admin (Signals).
* Without a connection the program works check_days days. A phone with internet can renew it: the program shows a code, the
  website gives the reply (renew_reply). A blocked computer gets no valid reply, because the secret is of the linked one.
"""
import hashlib
import hmac
import re
import secrets
from datetime import datetime

from app.extensions import db
from app.models.desktop_device import DesktopDevice, DesktopMoveGrant
from app.models.gold_grant import GoldGrant
from app.models.plan_grant import PlanGrant
from app.models.promo_grant import PromoGrant
from app.models.signal import Signal
from app.services.plans import DESKTOP_RULES

HW_RE = re.compile(r'^[a-f0-9]{64}$')
RENEW_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'       # 32 letters without 0/O/1/I
RENEW_CODE_LENGTH = 8
RENEW_REPLY_LENGTH = 10


def _of(user):
    return DesktopDevice.query.filter_by(user_id=user.id, kind='pc')


def period_start(user):
    """The moves are counted since the newest plan or code was activated (since ever when there was none)."""
    dates = [db.session.query(db.func.max(m.activated_at)).filter(m.user_id == user.id).scalar() for m in (PlanGrant, GoldGrant, PromoGrant)]
    return max([d for d in dates if d], default=datetime.min)


def moves(user):
    start = period_start(user)
    used = _of(user).filter_by(moved_in=True).filter(DesktopDevice.created_at >= start).count()
    extra = DesktopMoveGrant.query.filter(DesktopMoveGrant.user_id == user.id, DesktopMoveGrant.created_at >= start).count()
    allowed = DESKTOP_RULES['moves_per_plan'] + extra
    return {'used': used, 'allowed': allowed, 'left': max(0, allowed - used)}


def judge(user, hw_hash):
    """(what, device in place): 'first' | 'same' | 'move' | 'move_limit' | 'device_blocked'."""
    last = _of(user).filter(DesktopDevice.blocked_at.is_(None)).order_by(DesktopDevice.id.desc()).first()
    if last is not None and (last.hw_hash is None or last.hw_hash == hw_hash):
        return 'same', last
    if _of(user).filter(DesktopDevice.hw_hash == hw_hash, DesktopDevice.blocked_at.isnot(None)).first():
        return 'device_blocked', last
    if last is None:
        return 'first', None
    return ('move' if moves(user)['left'] else 'move_limit'), last


def replace_all(user, now, block):
    """The new computer takes the place: every earlier link ends; block = they may not come back."""
    _of(user).filter_by(revoked_at=None).update({'revoked_at': now})
    if block:
        _of(user).filter(DesktopDevice.blocked_at.is_(None)).update({'blocked_at': now})


def report_blocked(device, now):
    """A computer whose place was taken called the server. Reported once."""
    if device.seen_after_block_at:
        return
    from app.models.user import User
    device.seen_after_block_at = now
    user = db.session.get(User, device.user_id)
    if user is not None:
        # no user_id: the user must not see it among the own messages (/signals/my)
        db.session.add(Signal(user_name=(user.email or '')[:100], user_email=(user.email or '')[:120], type='security',
                              message=f'Windows program: "{device.label}" was replaced by another computer on {device.blocked_at:%d.%m.%Y}, '
                                      f'but it was used again today. It is locked now. Look at it before you allow another move.'))
    db.session.commit()


def allow_one_more_move(user, admin_id):
    """Admin: one more move, also back to a computer that was blocked before."""
    db.session.add(DesktopMoveGrant(user_id=user.id, admin_id=admin_id))
    _of(user).filter(DesktopDevice.blocked_at.isnot(None)).update({'blocked_at': None})
    db.session.commit()
    return moves(user)


def overview(user):
    """The computers of the account for the admin page, newest first."""
    return {'devices': _of(user).order_by(DesktopDevice.id.desc()).all(), 'moves': moves(user)}


# ---------------------------------------------------------------------------
# Renew without internet on the computer: code of the program -> reply of the website (on a phone)
# ---------------------------------------------------------------------------

def renew_secret(device):
    if not device.renew_secret:
        device.renew_secret = secrets.token_hex(32)
        db.session.commit()
    return device.renew_secret


def clean_code(text):
    return ''.join(ch for ch in (text or '').upper() if ch in RENEW_ALPHABET)


def reply_for(secret, code):
    digest = hmac.new(bytes.fromhex(secret), f'renew:{code}'.encode(), hashlib.sha256).digest()
    return ''.join(RENEW_ALPHABET[b % 32] for b in digest[:RENEW_REPLY_LENGTH])


def renew_reply(user, code, now=None):
    """The reply for the linked computer, or the reason why not: 'bad_code' | 'no_device' | 'no_plan'."""
    from app.services.desktop import offline_entries
    code = clean_code(code)
    if len(code) != RENEW_CODE_LENGTH:
        return None, 'bad_code'
    device = _of(user).filter_by(revoked_at=None).order_by(DesktopDevice.id.desc()).first()
    if device is None or not device.renew_secret:
        return None, 'no_device'
    if not offline_entries(user):
        return None, 'no_plan'
    device.last_seen_at = now or datetime.utcnow()
    db.session.commit()
    return reply_for(device.renew_secret, code), None
