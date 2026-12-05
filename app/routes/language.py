"""Interface language switch (services/i18n.py): remembers the choice in the cookie and tells the page to reload."""
from flask import Blueprint, request, jsonify

from app.services.i18n import SUPPORTED, COOKIE_NAME, COOKIE_MAX_AGE

language_bp = Blueprint('language', __name__)


@language_bp.route('/set-language', methods=['POST'])
def set_language():
    lang = (request.form.get('lang') or '').strip().lower()
    if lang not in SUPPORTED:
        return jsonify({'success': False}), 400
    resp = jsonify({'success': True, 'lang': lang})
    resp.set_cookie(COOKIE_NAME, lang, max_age=COOKIE_MAX_AGE, samesite='Lax')
    return resp
