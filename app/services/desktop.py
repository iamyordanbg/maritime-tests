"""
app/services/desktop.py
=======================
Server side of the Windows program (desktop/). Business rules only - HTTP is in routes/desktop_api.py.

* Linking: the signed-in user gets a one-time code on the website; the program swaps it for a device token.
  One account = ONE linked computer program (linking a new one ends the old one), which keeps the existing rule
  "2 devices: a phone and a computer, one at a time".
* What can be taken offline: only tests that an ACTIVE paid grant (Basic / Plus / Gold / Custom) covers and whose plan
  has 'offline' in services/plans.py (a Custom Promo: only with the generator's "offline solving" box). The test must already be chosen on the website (that is where the plan is bound
  to a test), so the program never changes who owns which test.
* Licence: a document signed with Ed25519 (config DESKTOP_LICENSE_PRIVATE_KEY). The program pins the public key at
  linking and checks the signature and the expiry date of every test while offline.
* Results solved offline are imported with the SAME scoring and counters as the website (services/results.py).
"""
import base64
import hashlib
import hmac
import json
import secrets
import time
from collections import deque
from datetime import datetime, timedelta
from types import SimpleNamespace

from flask import current_app
from sqlalchemy import func

from app.extensions import db
from app.models.desktop_device import DesktopDevice, DesktopPairing, DesktopResult
from app.models.promo_grant import PromoGrant
from app.models.result import TestResult
from app.models.test import Test, TestImage
from app.models.user import User
from app.services import desktop_devices as devices
from app.services.plans import DESKTOP_RULES, plan_offline, simulator_for
from app.services.results import save_result, score_answers
from app.utils.grants import find_active_grant_for_test, find_result_grant, grant_real_used

PROTOCOL = 1
PAIRING_MINUTES = 60                  # life of a one-time linking key
PAIRING_MAX_PER_HOUR = 20             # keys one account may ask for per hour ("Load a new key" can be pressed again)
CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'   # no 0/O/1/I
CODE_LENGTH = 20                      # 100 bits: the key is opened by a link, nobody types it
EXCHANGE_MAX_TRIES = 10               # wrong/any code attempts per address ...
EXCHANGE_WINDOW_SECONDS = 600         # ... in this time
TOUCH_SECONDS = 300                   # last_seen_at is refreshed at most this often
MAX_RESULTS_PER_SYNC = 50
OFFLINE_TEST_TYPES = ('test', 'mix', 'mistakes', 'all_mistakes', 'all_mistakes_test', 'all_mistakes_mix', 'all_mistakes_wrong', 'simulator')
RESEND_WINDOW = timedelta(minutes=2)    # the same answers saved by the website this close in time = the same run (its reply was lost on the way)
MAX_DURATION_SECONDS = 24 * 3600
TAKEN_AT_FUTURE_TOLERANCE = timedelta(minutes=10)    # clocks differ a little; further in the future is cut to "now"


class NotConfigured(Exception):
    """DESKTOP_LICENSE_PRIVATE_KEY is empty or not a valid key."""


class PairingLimit(Exception):
    """Too many codes asked in the last hour."""


class NotAllowed(Exception):
    """The test is not covered by an active paid plan with offline access."""


def _utcnow():
    return datetime.utcnow()


def iso(dt):
    return dt.strftime('%Y-%m-%dT%H:%M:%SZ') if dt else None


# ---------------------------------------------------------------------------
# Linking (code -> device token)
# ---------------------------------------------------------------------------

def normalize_code(code):
    return ''.join(ch for ch in (code or '').upper() if ch.isalnum())


def _code_hash(code):
    key = current_app.config['SECRET_KEY'].encode()
    return hmac.new(key, normalize_code(code).encode(), hashlib.sha256).hexdigest()


def _token_hash(token):
    return hashlib.sha256((token or '').encode()).hexdigest()


def create_pairing(user, now=None):
    """A new one-time linking key (shown once; only its hash is kept). Older unused keys stop working."""
    now = now or _utcnow()
    recent = DesktopPairing.query.filter(DesktopPairing.user_id == user.id,
                                         DesktopPairing.created_at > now - timedelta(hours=1)).count()
    if recent >= PAIRING_MAX_PER_HOUR:
        raise PairingLimit()
    DesktopPairing.query.filter_by(user_id=user.id, used_at=None).update({'used_at': now})
    raw = ''.join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
    db.session.add(DesktopPairing(user_id=user.id, code_hash=_code_hash(raw), created_at=now,
                                  expires_at=now + timedelta(minutes=PAIRING_MINUTES)))
    db.session.commit()
    return raw


def link_qr(key):
    """The page's QR of the link the program (and later the phone app) opens: maradtest://link?key=KEY."""
    return qr_image(f'maradtest://link?key={key}')


def qr_image(text):
    """QR as a PNG data URI."""
    import base64
    import io
    import qrcode
    img = qrcode.make(text, border=2, box_size=6)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()


_exchange_tries = {}


def exchange_blocked(key, now=None):
    """True when this address has used up its attempts (in-memory per worker: a brake, the code itself is the secret)."""
    now = now if now is not None else time.time()
    q = _exchange_tries.setdefault(key, deque())
    while q and q[0] <= now - EXCHANGE_WINDOW_SECONDS:
        q.popleft()
    if len(q) >= EXCHANGE_MAX_TRIES:
        return True
    q.append(now)
    return False


class PairRefused(Exception):
    """The key is right but this computer may not be linked: reason + what the program tells the user."""

    def __init__(self, reason, **info):
        super().__init__(reason)
        self.reason, self.info = reason, info


def pair_device(code, label, hw_hash, confirm=False, now=None):
    """(device, token) for a valid unused code, else None. The token is returned once and only its hash is stored.
    PairRefused: another computer is in place (the key stays usable, so the user can confirm)."""
    now = now or _utcnow()
    row = DesktopPairing.query.filter_by(code_hash=_code_hash(code), used_at=None).first()
    if not row or row.expires_at <= now:
        return None
    user = db.session.get(User, row.user_id)
    if not user or user.deleted_at:
        return None
    what, last = devices.judge(user, hw_hash)
    if what in ('device_blocked', 'move_limit'):
        raise PairRefused(what)
    if what == 'move' and not confirm:
        raise PairRefused('confirm_move', label=last.label, left=devices.moves(user)['left'])
    row.used_at = now
    devices.replace_all(user, now, block=what == 'move')
    token = secrets.token_urlsafe(32)
    device = DesktopDevice(user_id=user.id, token_hash=_token_hash(token), label=label[:80], created_at=now, last_seen_at=now,
                           hw_hash=hw_hash, moved_in=what == 'move')
    db.session.add(device)
    db.session.commit()
    return device, token


def is_blocked_token(token, now=None):
    """True for the token of a computer whose place was taken by another one (the use is reported to the admin)."""
    device = DesktopDevice.query.filter_by(token_hash=_token_hash(token)).first() if token else None
    if device is None or device.blocked_at is None:
        return False
    devices.report_blocked(device, now or _utcnow())
    return True


def authenticate(token, now=None):
    """(user, device) for a live device token, else None."""
    if not token:
        return None
    now = now or _utcnow()
    device = DesktopDevice.query.filter_by(token_hash=_token_hash(token)).first()
    if not device or not device.is_active():
        return None
    user = db.session.get(User, device.user_id)
    if not user or user.deleted_at:
        return None
    if not device.last_seen_at or (now - device.last_seen_at).total_seconds() > TOUCH_SECONDS:
        device.last_seen_at = now
        db.session.commit()
    return user, device


def active_devices(user):
    return DesktopDevice.query.filter_by(user_id=user.id, revoked_at=None).order_by(DesktopDevice.created_at.desc()).all()


def revoke_device(user, device_id, now=None):
    device = DesktopDevice.query.filter_by(id=device_id, user_id=user.id, revoked_at=None).first()
    if not device:
        return False
    device.revoked_at = now or _utcnow()
    db.session.commit()
    return True


# ---------------------------------------------------------------------------
# Licence signing
# ---------------------------------------------------------------------------

def _private_key():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    raw = current_app.config.get('DESKTOP_LICENSE_PRIVATE_KEY') or ''
    try:
        seed = base64.b64decode(raw, validate=True)
        if len(seed) != 32:
            raise ValueError('seed must be 32 bytes')
        return Ed25519PrivateKey.from_private_bytes(seed)
    except Exception as exc:
        raise NotConfigured('DESKTOP_LICENSE_PRIVATE_KEY is missing or invalid') from exc


def public_key_b64():
    from cryptography.hazmat.primitives import serialization
    pub = _private_key().public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(pub).decode()


def sign_text(text):
    return {'payload': text, 'signature': base64.b64encode(_private_key().sign(text.encode())).decode()}


def sign_licence(user, device, entries, now=None):
    """{'payload': <canonical JSON text>, 'signature': base64}. The program verifies the signature over the exact text."""
    now = now or _utcnow()
    payload = json.dumps({
        'v': PROTOCOL, 'user_id': user.id, 'device_id': device.id, 'issued_at': iso(now),
        'check_by': iso(now + timedelta(days=DESKTOP_RULES['check_days'])), 'check_days': DESKTOP_RULES['check_days'], 'warn_days': DESKTOP_RULES['warn_days'],
        'tests': [{k: e[k] for k in ('id', 'version', 'valid_until', 'attempts_left', 'plan')} for e in entries],
    }, sort_keys=True, separators=(',', ':'))
    return sign_text(payload)


# ---------------------------------------------------------------------------
# What may be taken offline
# ---------------------------------------------------------------------------

PAYLOAD_FORMAT = 2          # +1 when test_payload() gets something new: the copies kept in the programs are renewed


def test_version(test):
    """Changes whenever anything of test_payload() changes: a question, an answer, a picture, the name, the level, the administration
    (it decides how the simulator looks) or the payload itself (PAYLOAD_FORMAT). The program then downloads the test again."""
    h = hashlib.sha256((test.questions_json or '').encode())
    h.update(repr((PAYLOAD_FORMAT, test.title, test.category, test.level, test.administration)).encode())
    rows = (db.session.query(TestImage.question_id, TestImage.format, TestImage.storage, TestImage.r2_key,
                             func.length(TestImage.image_data))
            .filter(TestImage.test_id == test.id).order_by(TestImage.question_id).all())
    for row in rows:
        h.update(repr(tuple(row)).encode())
    return h.hexdigest()[:16]


def _plan_key(grant):
    return grant.plan if hasattr(grant, 'plan') else 'gold'      # PlanGrant is basic/plus; Gold and Custom Promo follow Gold


def grant_offline(grant):
    """May this grant's tests be solved without internet: a Custom Promo by its own box, every other grant by its plan."""
    if isinstance(grant, PromoGrant):
        return bool(grant.offline)
    return plan_offline(_plan_key(grant))


def covered_test_ids(user):
    ids = []
    for g in user.active_plan_grants():
        if g.library_test_id:
            ids.append(g.library_test_id)
    for g in list(user.active_gold_grants()) + list(user.active_promo_grants()):
        if getattr(g, 'revoked_at', None) is None:
            ids.extend(g.test_id_list())
    seen, ordered = set(), []
    for tid in ids:
        if tid not in seen:
            seen.add(tid)
            ordered.append(tid)
    return ordered


def offline_entries(user, now=None):
    """One entry per test that this user may take offline now (read-only: nothing is claimed or changed)."""
    now = now or _utcnow()
    entries = []
    for test_id in covered_test_ids(user):
        test = db.session.get(Test, test_id)
        grant = find_active_grant_for_test(user, test_id, now, accept=grant_offline) if test else None
        if not grant:
            continue
        left = max(0, (grant.quota or 0) - grant_real_used(grant, user.id, test_id))
        try:
            sim = simulator_for(test.level)
        except ValueError:
            sim = None
        entries.append({
            'id': test.id, 'title': test.title, 'category': test.category, 'level': test.level, 'administration': test.administration or '',
            'question_count': len(test.get_playable_questions()), 'version': test_version(test),
            'valid_until': iso(grant.expires_at), 'attempts_left': left, 'plan': _plan_key(grant), 'simulator': sim,
        })
    return entries


def test_payload(user, test_id, now=None):
    """Everything the program needs to run one test without the internet (includes the correct answers)."""
    from app.utils.images import inject_images
    entry = next((e for e in offline_entries(user, now) if e['id'] == test_id), None)
    if not entry:
        raise NotAllowed()
    test = db.session.get(Test, test_id)
    questions = inject_images(test_id, test.get_playable_questions())
    if test.administration == 'BG':          # the simulator page shows BG tests with soft hyphens (routes/test_taking.py)
        from app.services.hyphenation import soften_questions
        questions = [{**q, 'soft': {'question': soft['question'], 'options': [o['text'] for o in soft['options']]}}
                     for q, soft in zip(questions, soften_questions(questions))]
    return {k: entry[k] for k in ('id', 'title', 'category', 'level', 'administration', 'version', 'valid_until', 'simulator')} | {'questions': questions}


# ---------------------------------------------------------------------------
# Importing results solved offline
# ---------------------------------------------------------------------------

def _parse_taken_at(value, now):
    try:
        dt = datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ')
    except (TypeError, ValueError):
        return None
    return min(dt, now) if dt <= now + TAKEN_AT_FUTURE_TOLERANCE else now


def _clean_item(item, now):
    """Validated fields of one reported result, or None when the item is malformed."""
    try:
        client_id = str(item['client_id'])
        test_id = int(item['test_id'])
        test_type = item['test_type']
        duration = int(item.get('duration', 0))
        answers = {str(k): int(v) for k, v in dict(item['answers']).items()}
        question_ids = [int(q) for q in item.get('question_ids') or []]
    except (KeyError, TypeError, ValueError):
        return None
    taken_at = _parse_taken_at(item.get('taken_at'), now)
    if (not client_id or len(client_id) > 64 or test_type not in OFFLINE_TEST_TYPES or taken_at is None
            or not 0 <= duration <= MAX_DURATION_SECONDS):
        return None
    return dict(client_id=client_id, test_id=test_id, test_type=test_type, duration=duration, answers=answers,
                question_ids=question_ids, taken_at=taken_at)


def _import_one(user, device, it, now):
    test = db.session.get(Test, it['test_id'])
    if not test:
        return 'no_access', None
    is_active, grant = find_result_grant(SimpleNamespace(user_id=user.id, test_id=test.id, taken_at=it['taken_at']), now)
    # only paid grants of a plan with offline access, and the test was done while the grant was valid
    if isinstance(grant, PromoGrant) and not grant.offline:        # a promo without the offline box: another grant may cover it
        other = find_active_grant_for_test(user, test.id, it['taken_at'], accept=grant_offline)
        grant = other if other and other.activated_at <= it['taken_at'] else None
    if not grant or not hasattr(grant, 'quota') or not grant_offline(grant) or it['taken_at'] > grant.expires_at:
        return 'no_access', None
    same = (TestResult.query.filter(TestResult.user_id == user.id, TestResult.test_id == test.id, TestResult.test_type == it['test_type'],
                                    TestResult.answers_json == json.dumps(it['answers']),
                                    TestResult.id.notin_(db.session.query(DesktopResult.result_id).filter(DesktopResult.result_id.isnot(None))),
                                    TestResult.taken_at.between(it['taken_at'] - RESEND_WINDOW, it['taken_at'] + RESEND_WINDOW)).first())
    if same:
        return 'saved', same
    skip_quota = False
    from app.services.all_mistakes import RUN_TYPES, submit_decision
    if it['test_type'] in RUN_TYPES:          # same decision as the website's submit (routes/tests.py)
        error, _message, skip_quota = submit_decision(user, test.id)
        if error:
            return ('quota_exceeded' if error == 'quota_exceeded' else 'no_access'), None
    if not skip_quota and grant_real_used(grant, user.id, test.id) >= (grant.quota or 0):
        return 'quota_exceeded', None
    all_questions = test.get_playable_questions()
    if it['question_ids']:
        wanted = {str(q) for q in it['question_ids']}
        questions = [q for q in all_questions if str(q['id']) in wanted]
    else:
        questions = all_questions
    score, total, percent, passed = score_answers(questions, it['answers'], it['test_type'])
    result = save_result(user, test.id, it['answers'], it['test_type'], it['question_ids'], it['duration'],
                         score, total, percent, passed, owning_grant=None if skip_quota else grant, skip_quota=skip_quota, taken_at=it['taken_at'])
    db.session.flush()
    return 'saved', result


def accept_results(user, device, items, now=None):
    """Imports the reported results; a client_id that was already handled returns its first answer (safe retries)."""
    now = now or _utcnow()
    out = []
    for raw in items[:MAX_RESULTS_PER_SYNC]:
        it = _clean_item(raw, now) if isinstance(raw, dict) else None
        if it is None:
            out.append({'client_id': str(raw.get('client_id', '')) if isinstance(raw, dict) else '', 'status': 'invalid'})
            continue
        known = DesktopResult.query.filter_by(device_id=device.id, client_id=it['client_id']).first()
        if known:
            out.append({'client_id': it['client_id'], 'status': known.status, 'result_id': known.result_id})
            continue
        status, result = _import_one(user, device, it, now)
        db.session.add(DesktopResult(device_id=device.id, client_id=it['client_id'], status=status,
                                     result_id=result.id if result else None, created_at=now))
        db.session.commit()
        row = {'client_id': it['client_id'], 'status': status}
        if result:
            row.update(result_id=result.id, score=result.score, total=result.total, percent=result.percent, passed=result.passed)
        out.append(row)
    return out
