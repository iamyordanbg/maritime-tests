"""
app/routes/test_split.py
========================
Тест на части (js/test-split.js). Само HTTP - правилата са в app/services/test_split.py.
"""
from flask import Blueprint, jsonify, request, session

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
    """{"parts": 4} = the test is solved in 4 parts; {"parts": null} = the whole test again."""
    user, test = db.session.get(User, session['user_id']), db.get_or_404(Test, test_id)
    parts = (request.get_json(silent=True) or {}).get('parts')
    if parts is None:
        svc.turn_off(user.id, test_id)
    elif not user.has_active_plan() or not user_can_access_test(user, test):
        return jsonify({'ok': False}), 403
    elif type(parts) is not int or not svc.choose(user.id, test, parts):
        return jsonify({'ok': False}), 400
    db.session.commit()
    return jsonify({'ok': True})
