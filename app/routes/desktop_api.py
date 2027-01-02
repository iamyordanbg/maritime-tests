"""
app/routes/desktop_api.py
=========================
JSON API of the Windows program (desktop/). HTTP handling only - the rules are in app/services/desktop.py.
Authentication is the device token in "Authorization: Bearer <token>" (no cookies, so no CSRF). /session turns the token
into a website session for the program's own window.
"""
from functools import wraps

from flask import Blueprint, g, jsonify, request, send_file

from app.services import desktop as svc
from app.services import desktop_devices as devices
from app.services import desktop_engine as engine
from app.services import desktop_site as site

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
            return _json({'error': 'blocked' if svc.is_blocked_token(token) else 'unauthorized'}, 401)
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
    if not devices.HW_RE.match(str(body.get('hw') or '')):
        return _json({'error': 'update_required'}, 400)          # a version of the program from before the "one computer" rule
    try:
        public_key = svc.public_key_b64()
    except svc.NotConfigured:
        return _json({'error': 'not_configured'}, 503)
    try:
        paired = svc.pair_device(code, label, body['hw'], confirm=body.get('confirm') is True)
    except svc.PairRefused as refused:
        return _json({'error': refused.reason, **refused.info}, 409)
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
    account = {'name': (g.desktop_user.firstname or g.desktop_user.name or '').strip(), 'email': (g.desktop_user.email or '').strip()}     # only for the greeting; not part of the signed licence
    return _json({'protocol': svc.PROTOCOL, 'tests': entries, 'licence': licence, 'account': account, 'renew_secret': devices.renew_secret(g.desktop_device)})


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


# ---------------------------------------------------------------------------
# The program shows the website itself (app/services/desktop_site.py)
# ---------------------------------------------------------------------------

@desktop_api.route('/session', methods=['POST'])
@token_required
def web_session():
    """Signs the program's window in to the website as the linked account."""
    if not site.open_web_session(g.desktop_user, g.desktop_device):
        return _json({'error': 'not_allowed'}, 403)
    return _json({'ok': True})


@desktop_api.route('/site/manifest', methods=['GET'])
@token_required
def site_manifest():
    files = site.site_files()
    return _json({'version': site.files_version(files), 'files': files})


@desktop_api.route('/site/file/<path:name>', methods=['GET'])
@token_required
def site_file(name):
    full = site.site_file_path(name)
    if not full:
        return _json({'error': 'not_found'}, 404)
    resp = send_file(full, conditional=False)
    resp.headers['Cache-Control'] = 'no-store'
    return resp


@desktop_api.route('/engine', methods=['GET'])
@token_required
def engine_list():
    """The version of the program itself that this server has (signed list of its files)."""
    try:
        return _json(engine.signed_list())
    except (svc.NotConfigured, FileNotFoundError):
        return _json({'error': 'not_configured'}, 503)


@desktop_api.route('/engine/files', methods=['GET'])
@token_required
def engine_files():
    return _json({'files': engine.contents()})


@desktop_api.route('/site/context', methods=['GET'])
@token_required
def site_context():
    """What the pages show for this account, so the program can draw the same pages without internet."""
    return _json(site.offline_context(g.desktop_user))
