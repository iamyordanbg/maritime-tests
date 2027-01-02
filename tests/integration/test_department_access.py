"""One plan = one open department (services/department_access.py): the first test opens it, the last six are on Home, a closed test loses nothing."""
import json
from datetime import datetime, timedelta

import pytest
from werkzeug.security import generate_password_hash

from app.models.gold_grant import GoldGrant
from app.models.plan_grant import PlanGrant
from app.models.promo import PromoCode
from app.models.result import TestResult
from app.models.test import Test
from app.models.test_progress import TestProgress
from app.models.user import User
from app.services import department_access as access
from app.services.all_mistakes import summary
from app.services.dashboard_stats import compute_dashboard_view_data
from app.services.plan_state import plan_state
from app.services.plans import PLANS, activate_plan

QS = json.dumps([{'id': i, 'question': f'Q{i}', 'options': [{'letter': x, 'text': x, 'isCorrect': x == 'A'} for x in 'AB']} for i in range(1, 4)])


@pytest.fixture
def world(client, db):
    """A signed-in user, 8 Engine tests and 2 Deck ones."""
    user = User(name='Door', email='door@test.bg', password=generate_password_hash('Test123'), plan='free', is_active=True, is_admin=False, email_verified=True)
    engine = [Test(title=f'Engine {i}', level='Operational Level', category='engine', is_demo=False, questions_json=QS) for i in range(8)]
    deck = [Test(title=f'Deck {i}', level='Operational Level', category='deck', is_demo=False, questions_json=QS) for i in range(2)]
    db.session.add_all([user] + engine + deck)
    db.session.commit()
    client.post('/login', data={'email': user.email, 'password': 'Test123'}, headers={'X-Requested-With': 'XMLHttpRequest'})

    def fresh():
        """The tests share one session, so the User keeps its lists of plans; on the site every request reads them again."""
        for name in [n for n in vars(user) if n.startswith('_cached_')]:
            delattr(user, name)
        return user

    class Client:
        def get(self, *a, **k):
            fresh()
            return client.get(*a, **k)

        def post(self, *a, **k):
            fresh()
            return client.post(*a, **k)

    class W:
        pass
    w = W()
    w.fresh, w.user, w.engine, w.deck, w.client = fresh, user, [t.id for t in engine], [t.id for t in deck], Client()

    def buy(plan):
        activate_plan(user, plan)
        db.session.commit()
        return PlanGrant.query.filter_by(user_id=user.id).order_by(PlanGrant.id.desc()).first()

    def pick(test_id, **more):
        return w.client.post('/library/select', json={'test_id': test_id, **more})

    def home():
            return [t.id for c in compute_dashboard_view_data(fresh())['plan_cards'] for t in c['tests']]
    w.buy, w.pick, w.home = buy, pick, home
    yield w
    db.session.rollback()
    for M in (TestProgress, TestResult, PlanGrant, GoldGrant):
        M.query.filter_by(user_id=user.id).delete()
    PromoCode.query.filter(PromoCode.code.like('DOOR%')).delete()
    for t in engine + deck:
        db.session.delete(t)
    db.session.delete(user)
    db.session.commit()


def solve(db, w, test_id, wrong=False, n=1):
    for _ in range(n):
        db.session.add(TestResult(user_id=w.user.id, test_id=test_id, score=1, total=1, percent=100, passed=True, answers_json=json.dumps({'1': int(wrong)}),
                                  test_type='test', duration=1, question_ids_json='[1]', taken_at=datetime.utcnow()))
    db.session.commit()


def test_first_test_asks_and_opens_the_department(world):
    g = world.buy('basic')
    res = world.pick(world.engine[0])
    assert res.status_code == 409 and res.get_json()['confirm_department'] == 'engine' and g.department is None and world.home() == []
    assert world.pick(world.engine[0], confirm_department=True).get_json()['success']
    assert g.department == 'engine' and world.home() == [world.engine[0]]
    assert world.pick(world.engine[1]).get_json()['success']          # asked only once
    res = world.pick(world.deck[0], confirm_department=True)
    assert res.status_code == 403 and g.department == 'engine'
    for path in ('', '/simulator', '/all-mistakes'):
        assert world.client.get(f'/test/{world.deck[0]}{path}').status_code == 302, path          # by address neither
    assert world.client.get(f'/test/{world.engine[5]}').status_code == 200


def test_home_keeps_the_last_six_and_a_closed_one_brings_the_older_back(world):
    world.buy('plus')
    world.pick(world.engine[0], confirm_department=True)
    for t in world.engine[1:7]:
        world.pick(t)
    e = world.engine
    assert world.home() == [e[6], e[5], e[4], e[3], e[2], e[1]]
    assert world.client.post('/library/close', json={'test_id': e[4]}).get_json()['success']
    assert world.home() == [e[6], e[5], e[3], e[2], e[1], e[0]]
    world.pick(e[2])
    assert world.home()[0] == e[2] and len(world.home()) == 6
    assert world.client.post('/library/close', json={'test_id': world.deck[0]}).status_code == 404
    assert [r['test'].id for r in summary(world.fresh())] == world.home()          # All Mistakes: the same tests in the same order
    html = world.client.get('/dashboard').get_data(as_text=True)
    assert html.count('class="dash-close-test"') == 6 and html.count('fa-infinity') == html.count('class="dash-tests-count"') == 6          # Plus has no limit to count
    assert world.client.get('/all-mistakes').get_data(as_text=True).count('class="dash-close-test"') == 6


def test_closing_keeps_progress_history_and_the_count(world, db):
    world.buy('basic')
    t = world.engine[0]
    world.pick(t, confirm_department=True)
    solve(db, world, t, n=3)
    assert world.client.post(f'/test-progress?test={t}&type=test', json={'question_ids': [1, 2], 'answers': {'1': 0}}).get_json()['ok']
    ids = lambda: [p['test_id'] for p in world.client.get('/test-progress').get_json()]
    before = ids()
    world.client.post('/library/close', json={'test_id': t})
    assert before == [t] and ids() == [] and TestProgress.query.filter_by(user_id=world.user.id).count() == 1
    assert len(world.client.get('/api/history').get_json()['items']) == 3
    world.pick(t)
    assert ids() == [t]
    html = world.client.get('/dashboard').get_data(as_text=True)
    assert '<b>97</b>/100' in html          # the limit of the test is not started again


def test_basic_stops_at_its_limit_per_test_and_plus_does_not(world, db):
    world.buy('basic')
    a, b = world.engine[:2]
    world.pick(a, confirm_department=True)
    solve(db, world, a, n=PLANS['basic']['tests_quota'])
    assert world.client.get(f'/test/{a}').status_code == 302 and world.client.get(f'/test/{b}').status_code == 200
    world.buy('plus')
    world.pick(a, confirm_department=True)
    solve(db, world, a, n=PLANS['basic']['tests_quota'] + 1)
    assert world.client.get(f'/test/{a}').status_code == 200


def test_plus_closes_basic_at_once_and_the_department_is_chosen_again(world):
    basic = world.buy('basic')
    world.pick(world.engine[0], confirm_department=True)
    assert plan_state(world.fresh())['buy'] == {'basic': False, 'plus': True, 'gold': True}
    plus = world.buy('plus')
    assert basic.expires_at <= datetime.utcnow() and plus.department is None and plus.quota is None
    assert world.client.get(f'/test/{world.engine[0]}').status_code == 302
    assert world.pick(world.deck[0], confirm_department=True).get_json()['success'] and world.home() == [world.deck[0]]
    assert plan_state(world.fresh())['buy'] == {'basic': False, 'plus': False, 'gold': True}
    assert world.client.post('/billing/checkout/plus').headers['Location'].endswith('/dashboard')


def test_gold_account_opens_its_own_department_and_a_second_code_waits(world, db):
    for code in ('DOOR1', 'DOOR2'):
        db.session.add(PromoCode(code=code, client_name='x', access_type='Gold', is_custom=False, is_active=True, duration_days=30, usage_limit_type='single',
                                 expires_at=datetime.utcnow() + timedelta(days=300)))
    db.session.commit()
    assert world.client.get('/activate?code=DOOR1').headers['Location'].endswith('/library')
    g = GoldGrant.query.filter_by(user_id=world.user.id).one()
    assert g.by_department and g.quota is None
    world.pick(world.deck[1], confirm_department=True)
    assert world.home() == [world.deck[1]] and world.pick(world.engine[0]).status_code == 403
    assert world.client.get('/activate?code=DOOR2').status_code == 200 and GoldGrant.query.filter_by(user_id=world.user.id).count() == 1


def test_offline_tests_follow_the_plan(world):
    g = world.buy('basic')
    world.pick(world.engine[0], confirm_department=True)
    for t in world.engine[1:]:
        world.pick(t)
    assert access.offline_ids(g) == world.home() and len(access.offline_ids(g)) == 6
    g.plan = 'plus'
    assert set(access.offline_ids(g)) >= set(world.engine) and not set(access.offline_ids(g)) & set(world.deck)


def test_library_tells_the_browser_what_is_open(world):
    import re
    world.buy('plus')
    lib = lambda: json.loads(re.search(r'window.LIB = (\{.*?\});', world.client.get('/library').get_data(as_text=True), re.S).group(1))
    assert lib()['door']['department'] is None
    world.pick(world.engine[0], confirm_department=True)
    state = lib()
    assert state['door']['department'] == 'engine' and re.fullmatch(r'\d\d\.\d\d\.\d{4}', state['door']['until'])
    assert state['solve'][str(world.engine[0])]['all'] == 'solve_2' and not state['has_unassigned_plan_grant']


def test_an_old_purchase_finishes_on_its_own_terms(world, db):
    now = datetime.utcnow()
    db.session.add(PlanGrant(user_id=world.user.id, plan='basic', quota=30, tests_used=0, library_test_id=world.engine[0], activated_at=now, expires_at=now + timedelta(days=5)))
    db.session.commit()
    assert world.home() == [world.engine[0]]
    assert world.pick(world.engine[1]).status_code == 400
    assert 'dash-close-test' not in world.client.get('/dashboard').get_data(as_text=True)
    assert all(plan_state(world.fresh())['buy'].values())
