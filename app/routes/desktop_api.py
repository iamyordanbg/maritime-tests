"""
app/routes/desktop_api.py
=========================
JSON API of the Windows program (desktop/). HTTP handling only - the rules are in app/services/desktop.py.
Authentication is the device token in "Authorization: Bearer <token>" (no cookies, so no CSRF and no website session).
"""
from functools import wraps

from flask import Blueprint, g, jsonify, request

from app.extensions import db
from app.services import desktop as svc

desktop_api = Blueprint('desktop_api', __name__, url_prefix='/api/desktop')


def _json(payload, status=200):
    resp = jsonify(payload)
    resp.status_code = status
    resp.headers['Cache-Control'] = 'no-store'
    return resp


def token_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        header = request.headers.get('Authorization', '')
        token = header[7:].strip() if header.lower().startswith('bearer ') else ''
        found = svc.authenticate(token)
        if not found:
            return _json({'error': 'unauthorized'}, 401)
        g.desktop_user, g.desktop_device = found
        return f(*args, **kwargs)
    return wrapper


@desktop_api.route('/pair', methods=['POST'])
def pair():
    """Swaps the one-time code from the website for a device token (the licence public key is pinned by the program)."""
    if svc.exchange_blocked(request.remote_addr or 'unknown'):
        return _json({'error': 'too_many_attempts'}, 429)
    body = request.get_json(silent=True) or {}
    code, label = body.get('code'), (body.get('label') or '').strip()
    if not code or not label:
        return _json({'error': 'invalid_request'}, 400)
    try:
        public_key = svc.public_key_b64()
    except svc.NotConfigured:
        return _json({'error': 'not_configured'}, 503)
    paired = svc.pair_device(code, label)
    if not paired:
        return _json({'error': 'invalid_code'}, 400)
    device, token = paired
    return _json({'protocol': svc.PROTOCOL, 'token': token, 'licence_public_key': public_key})


@desktop_api.route('/manifest', methods=['GET'])
@token_required
def manifest():
    """The tests this account may keep offline now, plus the signed licence for them."""
    try:
        entries = svc.offline_entries(g.desktop_user)
        licence = svc.sign_licence(g.desktop_user, g.desktop_device, entries)
    except svc.NotConfigured:
        return _json({'error': 'not_configured'}, 503)
    return _json({'protocol': svc.PROTOCOL, 'tests': entries, 'licence': licence})


@desktop_api.route('/tests/<int:test_id>', methods=['GET'])
@token_required
def download_test(test_id):
    try:
        return _json(svc.test_payload(g.desktop_user, test_id))
    except svc.NotAllowed:
        return _json({'error': 'not_allowed'}, 403)


@desktop_api.route('/results', methods=['POST'])
@token_required
def results():
    body = request.get_json(silent=True) or {}
    items = body.get('results')
    if not isinstance(items, list) or len(items) > svc.MAX_RESULTS_PER_SYNC:
        return _json({'error': 'invalid_request', 'max': svc.MAX_RESULTS_PER_SYNC}, 400)
    return _json({'results': svc.accept_results(g.desktop_user, g.desktop_device, items)})


@desktop_api.route('/unlink', methods=['POST'])
@token_required
def unlink():
    svc.revoke_device(g.desktop_user, g.desktop_device.id)
    return _json({'ok': True})
