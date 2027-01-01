"""
app/routes/test_split.py
========================
Тест на части (js/test-split.js). Само HTTP - правилата са в app/services/test_split.py.
"""
from flask import Blueprint, jsonify, render_template, request, session

from app.extensions import db
from app.models.test import Test
from app.models.user import User
from app.permissions.roles import user_can_access_test
from app.services import test_split as svc
from app.utils.decorators import login_required

test_split_bp = Blueprint('test_split', __name__)


@test_split_bp.route('/test/<int:test_id>/split', methods=['POST'])
@login_required
def split(test_id):
    """{"parts": 4} = the test is solved in 4 parts; {"parts": null} = the whole test again. Answers with the row of the parts for the card."""
    user, test = db.session.get(User, session['user_id']), db.get_or_404(Test, test_id)
    parts = (request.get_json(silent=True) or {}).get('parts')
    if parts is None:
        svc.turn_off(user.id, test_id)
        db.session.commit()
        return jsonify({'ok': True, 'html': ''})
    if not user.has_active_plan() or not user_can_access_test(user, test):
        return jsonify({'ok': False}), 403
    state = svc.choose(user.id, test, parts) if type(parts) is int else None
    db.session.commit()
    if not state:
        return jsonify({'ok': False}), 400
    return jsonify({'ok': True, 'html': render_template('user/_test_parts.html', test_id=test_id, split=state)})
