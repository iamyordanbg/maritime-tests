"""Test server for desktop/test/e2e.test.js: the real Flask app with a throw-away database and one seeded account.
Usage: python3 -I e2e_server.py <port> <database file>. Prints 'READY {json}' when it is serving."""
import base64, json, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
import config as C
port, db_file = int(sys.argv[1]), sys.argv[2]
C.TestingConfig.SQLALCHEMY_DATABASE_URI = 'sqlite:///' + db_file
from datetime import datetime, timedelta
from app import create_app
from app.extensions import db
from app.models.plan_grant import PlanGrant
from app.models.test import Test, TestImage
from app.models.user import User
from app.services import desktop as svc
from werkzeug.security import generate_password_hash

PNG = base64.b64encode(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')).decode()
app = create_app('testing')
app.config['DESKTOP_LICENSE_PRIVATE_KEY'] = base64.b64encode(bytes(range(1, 33))).decode()
questions = [{'id': i, 'question': f'Question {i}', 'has_image': i == 1, 'options': [
    {'letter': 'A', 'text': 'right', 'isCorrect': True}, {'letter': 'B', 'text': 'wrong', 'isCorrect': False}]} for i in (1, 2, 3, 4)]
with app.app_context():
    db.drop_all(); db.create_all()
    user = User(name='E2E', email='e2e@test.bg', password=generate_password_hash('x'), plan='basic', is_active=True, is_admin=False, email_verified=True)
    test = Test(title='Deck E2E', level='Operational Level', category='deck', is_demo=False, questions_json=json.dumps(questions))
    other = Test(title='Not mine', level='Operational Level', category='deck', is_demo=False, questions_json=json.dumps(questions))
    db.session.add_all([user, test, other]); db.session.commit()
    db.session.add(TestImage(test_id=test.id, question_id=1, image_data=PNG, format='png', storage='db'))
    now = datetime.utcnow()
    db.session.add(PlanGrant(user_id=user.id, plan='basic', quota=2, tests_used=0, library_test_id=test.id, activated_at=now - timedelta(hours=1), expires_at=now + timedelta(days=7)))
    db.session.commit()
    ids = dict(test_id=test.id, other_id=other.id, user_id=user.id)
    first_code = svc.create_pairing(user)

@app.route('/_e2e/code')
def e2e_code():
    with app.app_context():
        return json.dumps({'code': svc.create_pairing(db.session.get(User, ids['user_id']))})

@app.route('/_e2e/reset/<int:quota>')
def e2e_reset(quota):
    from app.models.result import TestResult
    with app.app_context():
        TestResult.query.delete()
        PlanGrant.query.update({'quota': quota, 'tests_used': 0})
        db.session.commit()
    return 'ok'

print('READY ' + json.dumps(dict(ids, code=first_code)), flush=True)
app.run(port=port, threaded=True, use_reloader=False)
