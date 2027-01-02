"""Test server for desktop/test/e2e.test.js: the real Flask app with a throw-away database and one seeded account.
Usage: python3 -I e2e_server.py <port> <database file> [quota] [keep]. "keep" serves the database as it is (a server that was stopped and came back). Prints 'READY {json}' when it is serving."""
import base64, json, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
import config as C
port, db_file = int(sys.argv[1]), os.path.abspath(sys.argv[2])
quota = int(sys.argv[3]) if len(sys.argv) > 3 else 2
keep = 'keep' in sys.argv[4:]
C.TestingConfig.SQLALCHEMY_DATABASE_URI = os.environ.get('E2E_DATABASE_URL') or 'sqlite:///' + db_file          # E2E_DATABASE_URL: an empty PostgreSQL database, as on the server
from datetime import datetime, timedelta
from app import create_app
from app.extensions import db
from app.models.plan_grant import PlanGrant
from app.models.test import Test, TestImage
from app.models.user import User
from app.services import desktop as svc, desktop_engine
from werkzeug.security import generate_password_hash

PNG = base64.b64encode(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')).decode()
app = create_app('testing')
desktop_engine.ROOT = os.environ.get('E2E_ENGINE_ROOT') or desktop_engine.ROOT          # another version of the program than the one that is tested
app.config['DESKTOP_LICENSE_PRIVATE_KEY'] = base64.b64encode(bytes(range(1, 33))).decode()
questions = [{'id': i, 'question': f'Question {i}', 'has_image': i == 1, 'options': [
    {'letter': 'A', 'text': 'right', 'isCorrect': True}, {'letter': 'B', 'text': 'wrong', 'isCorrect': False}]} for i in (1, 2, 3, 4)]
with app.app_context():
  if keep:
    ids, first_code = dict(test_id=1, other_id=2, user_id=db.session.query(User.id).filter_by(email='e2e@test.bg').scalar()), None
  else:
    db.drop_all(); db.create_all()
    user = User(name='E2E', email='e2e@test.bg', password=generate_password_hash('x'), plan='basic', is_active=True, is_admin=False, email_verified=True)
    test = Test(title='Deck E2E', level='Operational Level', category='deck', administration='BG', is_demo=False, questions_json=json.dumps(questions))
    other = Test(title='Not mine', level='Operational Level', category='deck', is_demo=False, questions_json=json.dumps(questions))
    db.session.add_all([user, test, other]); db.session.commit()
    db.session.add(TestImage(test_id=test.id, question_id=1, image_data=PNG, format='png', storage='db'))
    now = datetime.utcnow()
    db.session.add(PlanGrant(user_id=user.id, plan='basic', quota=quota, tests_used=0, library_test_id=test.id, activated_at=now - timedelta(hours=1), expires_at=now + timedelta(days=50)))
    db.session.commit()
    ids = dict(test_id=test.id, other_id=other.id, user_id=user.id)
    first_code = svc.create_pairing(user)

@app.route('/_e2e/code')
def e2e_code():
    with app.app_context():
        return json.dumps({'code': svc.create_pairing(db.session.get(User, ids['user_id']))})

@app.route('/_e2e/renew/<code>')
def e2e_renew(code):
    from app.services.desktop_devices import renew_reply
    with app.app_context():
        return json.dumps({'reply': renew_reply(db.session.get(User, ids['user_id']), code)[0]})

@app.route('/_e2e/plus')
def e2e_plus():          # a plan with All Mistakes
    with app.app_context():
        PlanGrant.query.update({'plan': 'plus'})
        db.session.get(User, ids['user_id']).plan = 'plus'
        db.session.commit()
    return 'ok'

@app.route('/_e2e/reset/<int:quota>')
def e2e_reset(quota):
    from app.models.result import TestResult
    with app.app_context():
        TestResult.query.delete()
        PlanGrant.query.update({'quota': quota, 'tests_used': 0})
        db.session.commit()
    return 'ok'

@app.before_request
def e2e_old_server():
    from flask import request
    if os.path.exists(db_file + '.old') and (request.path.startswith('/api/desktop/session') or request.path.startswith('/api/desktop/site')):
        return 'not found', 404          # a server without the addresses of this program

print('READY ' + json.dumps(dict(ids, code=first_code)), flush=True)
print('', flush=True)
app.run(port=port, threaded=True, use_reloader=False)
