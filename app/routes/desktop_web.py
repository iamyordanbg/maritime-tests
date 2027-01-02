"""
app/routes/desktop_web.py
=========================
Website page "Windows program": download link, one-time linking code and the linked computer. HTTP handling only;
the rules are in app/services/desktop.py.
"""
import re

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session, url_for

from app.extensions import db
from app.models.user import User
from app.services import desktop as svc
from app.services import desktop_devices as rules
from app.services.plans import PLANS
from app.utils.decorators import login_required

desktop_web = Blueprint('desktop_web', __name__)

_PHONE_UA = re.compile(r'Android|iPhone|iPod|Mobile', re.I)       # a phone shows the phone version of the page (tablets and computers: the program)


def _user():
    return db.session.get(User, session['user_id'])


def _app_address():
    """The permanent address in the QR for phones and tablets (route app_for_phone)."""
    scheme = request.headers.get('X-Forwarded-Proto', request.scheme).split(',')[0].strip()
    return f"{scheme}://{request.host}{url_for('desktop_web.app_for_phone')}"


def _page_context(user):
    """What the content of /desktop needs; the same for the page and for the popup."""
    devices = svc.active_devices(user)
    return dict(
        user=user, app_qr=svc.qr_image(_app_address()) if devices else '',
        download_url=current_app.config.get('DESKTOP_DOWNLOAD_URL') or '',
        is_phone=bool(_PHONE_UA.search(request.headers.get('User-Agent', ''))),
        app_url_android=current_app.config.get('MOBILE_APP_URL_ANDROID') or '',
        app_url_ios=current_app.config.get('MOBILE_APP_URL_IOS') or '',
        download_url_mac=current_app.config.get('DESKTOP_DOWNLOAD_URL_MAC') or '',
        offline_plans=[p['name'] for p in PLANS.values() if p['offline']],
        has_offline=bool(svc.offline_entries(user)),
        devices=devices, code_minutes=svc.PAIRING_MINUTES, moves=rules.moves(user))


@desktop_web.route('/app')
def app_for_phone():
    """The QR of step 2: the app of the phone that scanned it. While there is no app: the page that says so."""
    agent = request.headers.get('User-Agent', '')
    store = ('MOBILE_APP_URL_IOS' if re.search(r'iPhone|iPad|iPod', agent) else 'MOBILE_APP_URL_ANDROID' if 'Android' in agent else None)
    return redirect((store and current_app.config.get(store)) or url_for('desktop_web.desktop_page'))


@desktop_web.route('/desktop')
@login_required
def desktop_page():
    user = _user()
    if user.is_admin:
        return redirect(url_for('admin.admin_dashboard'))
    return render_template('user/desktop.html', **_page_context(user))


@desktop_web.route('/desktop/popup')
@login_required
def desktop_popup():
    """The content of the page without the page around it: the glass popup of a computer fills itself with this."""
    user = _user()
    if user.is_admin:
        return ('', 204)
    return render_template('user/_desktop_body.html', **_page_context(user))


@desktop_web.route('/desktop/code', methods=['POST'])
@login_required
def desktop_code():
    try:
        key = svc.create_pairing(_user())
        return jsonify({'code': key, 'qr': svc.link_qr(key), 'minutes': svc.PAIRING_MINUTES})
    except svc.PairingLimit:
        return jsonify({'error': 'limit'}), 429


@desktop_web.route('/desktop/devices/<int:device_id>/unlink', methods=['POST'])
@login_required
def desktop_unlink(device_id):
    return jsonify({'ok': svc.revoke_device(_user(), device_id)})


@desktop_web.route('/desktop/renew', methods=['POST'])
@login_required
def desktop_renew():
    """The program without internet shows a code; the user types it here on a phone and gets the reply for the program."""
    body = request.get_json(silent=True) or {}
    reply, why = rules.renew_reply(_user(), body.get('code'))
    if why:
        return jsonify({'error': why}), 400
    return jsonify({'reply': reply})
