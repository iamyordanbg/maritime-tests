"""
app/routes/test_progress.py
===========================
Незавършени тестове (js/test-progress.js, js/unfinished-tests.js). Само HTTP - правилата са в app/services/test_progress.py.
"""
from flask import Blueprint, jsonify, request, session

from app.extensions import db
from app.models.user import User
from app.services import test_progress as svc
from app.utils.decorators import login_required

test_progress_bp = Blueprint('test_progress', __name__)
MAX_BODY = 200_000


@test_progress_bp.route('/test-progress', methods=['GET', 'POST', 'DELETE'])
@login_required
def test_progress():
    """?test=&type= one test (GET, POST = save, DELETE); without them the list for Home, ?every=1 all of them for the program."""
    user = db.session.get(User, session['user_id'])
    test_id, kind = request.args.get('test', type=int), request.args.get('type', '')
    if not test_id:
        answer = svc.everything(user) if request.args.get('every') else svc.unfinished(user)
    elif request.method == 'POST':
        if (request.content_length or 0) > MAX_BODY:
            return jsonify({'ok': False}), 413
        answer = {'ok': svc.save(user, test_id, kind, request.get_json(silent=True))}
    elif request.method == 'DELETE':
        svc.drop(user.id, test_id, kind)
        db.session.commit()
        answer = {'ok': True}
    else:
        answer = svc.of(user, test_id, kind)
    res = jsonify(answer)
    res.headers['Cache-Control'] = 'no-store'
    return res
