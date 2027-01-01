"""
tests/integration/test_all_mistakes.py
======================================
All Mistakes: достъп по план/промо флаг/срок, натрупване на грешки, страница, старт, submit.
"""
import json
import re
from datetime import datetime, timedelta

import pytest
from werkzeug.security import generate_password_hash

from app.models.user import User
from app.models.test import Test
from app.models.result import TestResult
from app.models.plan_grant import PlanGrant
from app.models.gold_grant import GoldGrant
from app.models.promo_grant import PromoGrant
from app.models.promo import PromoCode
from app.services import all_mistakes as svc
from app.services.plans import ALL_MISTAKES
from app.services import all_mistakes_pass as passes
from app.models.all_mistakes_pass import AllMistakesPass
from app.models.payment import Payment

AJAX = {'X-Requested-With': 'XMLHttpRequest'}
UNLOCK = svc.ALL_MISTAKES['unlock_tests']
QUESTIONS = [{'id': i, 'question': f'Q{i}', 'options': [{'text': 'ok', 'isCorrect': True},
                                                       {'text': 'bad', 'isCorrect': False}]} for i in (1, 2, 3)]


@pytest.fixture
def env(db):
    """Тест с 3 въпроса + помощник за създаване на потребители/резултати."""
    test = Test(title='AM Test', level='Operational Level', category='deck', is_demo=False,
                questions_json=json.dumps(QUESTIONS))
    db.session.add(test)
    db.session.commit()
    created = []

    class Env:
        pass
    e = Env()
    e.test = test

    def make_user(name):
        u = User(name=name, email=f'{name}@am.test', password=generate_password_hash('Test123'),
                 plan='free', is_active=True, is_admin=False, email_verified=True)
        db.session.add(u)
        db.session.commit()
        created.append(u)
        return u

    def add_result(user, answers, when=None, test_type='test'):
        r = TestResult(user_id=user.id, test_id=test.id, score=0, total=len(answers), percent=0, passed=False,
                       answers_json=json.dumps(answers), test_type=test_type, duration=1,
                       question_ids_json='[]', taken_at=when or datetime.utcnow())
        db.session.add(r)
        db.session.commit()
        return r

    def plan_grant(user, plan, days=10, started=None):
        g = PlanGrant(user_id=user.id, plan=plan, quota=50, tests_used=0, library_test_id=test.id,
                      activated_at=started or datetime.utcnow() - timedelta(days=1),
                      expires_at=datetime.utcnow() + timedelta(days=days))
        db.session.add(g)
        db.session.commit()
        return g

    def unlock(user, when=None):
        """ALL_MISTAKES['unlock_tests'] верни (без грешки) решавания - отключва All Mistakes."""
        for _ in range(UNLOCK):
            add_result(user, {'1': 0}, when=when, test_type='test')

    def closed_grant(user):
        """A Custom code without All Mistakes: the only running access where it is locked."""
        now = datetime.utcnow()
        g = PromoGrant(user_id=user.id, test_ids=json.dumps([test.id]), quota=50, activated_at=now, expires_at=now + timedelta(days=5), all_mistakes=False)
        db.session.add(g)
        db.session.commit()
        return g

    e.closed_grant = closed_grant
    e.make_user, e.add_result, e.plan_grant, e.unlock = make_user, add_result, plan_grant, unlock
    yield e
    db.session.rollback()
    for model in (AllMistakesPass, TestResult, PlanGrant, GoldGrant, PromoGrant):
        model.query.filter(model.user_id.in_([u.id for u in created])).delete(synchronize_session=False)
    Payment.query.filter(Payment.user_id.in_([u.id for u in created])).delete(synchronize_session=False)
    for u in created:
        db.session.delete(u)
    db.session.delete(test)
    db.session.commit()


def _login(client, user):
    client.post('/login', data={'email': user.email, 'password': 'Test123'}, headers=AJAX)


# ---------- помощници ----------

def _expire(db, g, days_ago):
    """Прави grant-а изтекъл преди `days_ago` дни."""
    g.expires_at = datetime.utcnow() - timedelta(days=days_ago)
    db.session.commit()


def _gold(db, u, env, expires_in_days, started_days_ago=40):
    now = datetime.utcnow()
    g = GoldGrant(user_id=u.id, test_ids=json.dumps([env.test.id]), quota=150, tests_used=0,
                  activated_at=now - timedelta(days=started_days_ago), expires_at=now + timedelta(days=expires_in_days),
                  grace_until=now + timedelta(days=expires_in_days + 60))
    db.session.add(g)
    db.session.commit()
    return g


def _submit(client, test_id, answers):
    return client.post(f'/test/{test_id}/submit', json={'answers': answers, 'test_type': 'all_mistakes',
                                                        'question_ids': [int(k) for k in answers], 'duration': 5})


def _used_credits(u, env, g):
    return svc.quota_used(u.id, [env.test.id], g.activated_at)


# ---------- кой има функцията и в какъв режим ----------

def test_every_paid_plan_has_the_feature(env):
    for plan in ('basic', 'plus'):
        u = env.make_user(plan + '1')
        env.plan_grant(u, plan)
        assert svc.entitlements(u)[env.test.id]['mode'] == 'active'


def test_gold_grant_has_feature(db, env):
    u = env.make_user('gold1')
    _gold(db, u, env, 5)
    assert svc.entitlements(u)[env.test.id]['mode'] == 'active'


def test_promo_grant_needs_flag(db, env):
    with_flag, without = env.make_user('promoyes'), env.make_user('promono')
    now = datetime.utcnow()
    for u, flag in ((with_flag, True), (without, False)):
        db.session.add(PromoGrant(user_id=u.id, test_ids=json.dumps([env.test.id]), quota=50, activated_at=now,
                                  expires_at=now + timedelta(days=5), all_mistakes=flag))
    db.session.commit()
    assert env.test.id in svc.entitlements(with_flag)
    assert svc.entitlements(without)[env.test.id]['mode'] == 'offer'


def test_expired_subscription_is_review_only_for_review_days(db, env):
    plus, gold = env.make_user('plusexp'), env.make_user('goldexp')
    _expire(db, env.plan_grant(plus, 'plus'), 1)
    g = _gold(db, gold, env, -3)
    for u in (plus, gold):
        ent = svc.entitlements(u)[env.test.id]
        assert ent['mode'] == 'review'
    # Gold's stored 60-day grace is NOT used: review window comes from config (review_days)
    assert svc.entitlements(gold)[env.test.id]['ends_at'] == g.expires_at + timedelta(days=svc.ALL_MISTAKES['review_days'])


def test_nothing_after_review_window(db, env):
    plus, gold = env.make_user('plusgone'), env.make_user('goldgone')
    _expire(db, env.plan_grant(plus, 'plus'), svc.ALL_MISTAKES['review_days'] + 1)
    _gold(db, gold, env, -(svc.ALL_MISTAKES['review_days'] + 1))
    assert svc.entitlements(plus) == {} and svc.entitlements(gold) == {}


def test_paid_pass_gives_pass_mode(db, env):
    u = env.make_user('passmode')
    _expire(db, env.plan_grant(u, 'plus'), 2)
    passes.grant_pass(u, env.test.id)
    db.session.commit()
    ent = svc.entitlements(u)[env.test.id]
    assert ent['mode'] == 'pass' and ent['pass_'].quota == svc.ALL_MISTAKES['tests_quota']


def test_pass_survives_past_review_window(db, env):
    u = env.make_user('passlate')
    _expire(db, env.plan_grant(u, 'plus'), svc.ALL_MISTAKES['review_days'] + 5)
    passes.grant_pass(u, env.test.id)
    db.session.commit()
    assert svc.entitlements(u)[env.test.id]['mode'] == 'pass'


# ---------- грешки ----------

def test_mistakes_union_across_all_test_types_and_new_ones_added(env):
    u = env.make_user('union')
    env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1, '2': 0}, test_type='test')           # грешка: 1
    ent = svc.entitlements(u)[env.test.id]
    assert svc.mistakes_of(u.id, env.test, ent) == {'1'}
    env.add_result(u, {'1': 0, '3': 1}, test_type='mix')            # 1 вече е верен, но остава; нова: 3
    env.add_result(u, {'2': 1}, test_type='simulator')              # нова: 2
    assert svc.mistakes_of(u.id, env.test, ent) == {'1', '2', '3'}


def test_results_before_activation_ignored(env):
    u = env.make_user('before')
    env.plan_grant(u, 'plus', started=datetime.utcnow() - timedelta(days=1))
    env.add_result(u, {'1': 1}, when=datetime.utcnow() - timedelta(days=5))
    assert svc.mistakes_of(u.id, env.test, svc.entitlements(u)[env.test.id]) == set()


def test_mistakes_stop_growing_after_subscription_end(db, env):
    u = env.make_user('capped')
    g = env.plan_grant(u, 'plus', started=datetime.utcnow() - timedelta(days=20))
    env.add_result(u, {'1': 1}, when=datetime.utcnow() - timedelta(days=15))
    _expire(db, g, 5)
    env.add_result(u, {'2': 1}, when=datetime.utcnow())             # решено СЛЕД края (напр. платен достъп)
    assert svc.mistakes_of(u.id, env.test, svc.entitlements(u)[env.test.id]) == {'1'}


def test_other_users_results_not_counted(env):
    a, b = env.make_user('usera'), env.make_user('userb')
    env.plan_grant(a, 'plus')
    env.add_result(b, {'1': 1})
    assert svc.mistakes_of(a.id, env.test, svc.entitlements(a)[env.test.id]) == set()


# ---------- отключване ----------

def test_locked_until_unlock_tests_solved(client, env):
    u = env.make_user('lockedyet')
    env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1})
    _login(client, u)
    html = client.get('/all-mistakes').get_data(as_text=True)
    assert 'Locked' in html and 'amLockedModal' in html
    assert 'class="auth-overlay" id="amLockedModal"' in html and 'auth-panel narrow center' in html and 'am-modal' not in html
    assert '>#1</span>' in html and 'js-am-locked' in html and f'data-needed="{UNLOCK}"' in html and 'data-solved="1"' in html
    resp = client.get(f'/test/{env.test.id}/all-mistakes')
    assert resp.status_code == 302 and resp.headers['Location'].endswith('/all-mistakes')
    assert client.get(f'/all-mistakes/{env.test.id}/review').status_code == 302
    assert _submit(client, env.test.id, {'1': 0}).status_code == 403


def test_only_test_and_mix_count_for_unlock(env):
    u = env.make_user('unlockkinds')
    env.plan_grant(u, 'plus')
    start = svc.entitlements(u)[env.test.id]['start']
    for kind in ('mistakes', 'all_mistakes', 'simulator'):
        env.add_result(u, {'1': 0}, test_type=kind)
    assert svc.unlock_progress(u.id, env.test.id, start) == (0, UNLOCK)
    for kind in ('test', 'mix'):
        env.add_result(u, {'1': 0}, test_type=kind)
    assert svc.unlock_progress(u.id, env.test.id, start)[0] == 2


def test_unlock_threshold_comes_from_config():
    assert svc.ALL_MISTAKES['unlock_tests'] >= 1 and svc.ALL_MISTAKES['price'] > 0
    assert svc.ALL_MISTAKES['tests_quota'] == 100 and svc.ALL_MISTAKES['review_days'] == 30 and svc.ALL_MISTAKES['days'] == 30


# ---------- страници ----------

def test_page_locked_for_a_code_without_it(client, env):
    u = env.make_user('lockedb')
    env.closed_grant(u)
    _login(client, u)
    html = client.get('/all-mistakes').get_data(as_text=True)
    assert 'AM Test' in html and 'Not included in your plan' in html and 'Locked' in html
    assert f'/all-mistakes/{env.test.id}/review' not in html and f'/test/{env.test.id}/all-mistakes' not in html


def test_page_lists_test_with_count_and_load(client, env):
    u = env.make_user('listplus')
    env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1, '2': 1, '3': 0})
    env.unlock(u)
    _login(client, u)
    html = client.get('/all-mistakes').get_data(as_text=True)
    assert 'AM Test' in html and '>#2</span>' in html and f'/all-mistakes/{env.test.id}/review' not in html and f'/test/{env.test.id}/all-mistakes" class="dash-action-btn blue"' in html


def test_page_requires_login(client):
    assert client.get('/all-mistakes').status_code in (302, 401)


def test_start_renders_only_wrong_questions(client, env):
    u = env.make_user('startplus')
    env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1, '2': 0, '3': 1})
    env.unlock(u)
    _login(client, u)
    html = client.get(f'/test/{env.test.id}/all-mistakes').get_data(as_text=True)
    assert "testType: 'all_mistakes_test'" in html and 'id="amTotal"' in html and 'totalQuestions: 2' in html


def test_way_of_solving_is_kept_and_shown_in_the_results(client, env):
    u = env.make_user('amways')
    g = env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1, '2': 1, '3': 1})
    env.unlock(u)
    _login(client, u)
    before = _used_credits(u, env, g)
    for n, (order, kind, label) in enumerate((('', 'all_mistakes_test', 'All Mistakes'), ('?order=mix', 'all_mistakes_mix', 'All Mistakes'),
                                              ('?order=mistakes', 'all_mistakes_wrong', 'All Mistakes · Mistakes'))):
        html = client.get(f'/test/{env.test.id}/all-mistakes{order}').get_data(as_text=True)
        assert f"testType: '{kind}'" in html and 'id="amTotal"' in html
        r = client.post(f'/test/{env.test.id}/submit', json={'answers': {'1': 1, '2': 0, '3': n}, 'test_type': kind, 'question_ids': [1, 2, 3], 'duration': 5})
        assert r.status_code == 200
        assert client.get('/api/history?offset=0&limit=1').get_json()['items'][0]['test_type'] == label
        assert label in client.get(f"/result/{r.get_json()['result_id']}").get_data(as_text=True)
    assert _used_credits(u, env, g) == before + 3          # each one costs one attempt


def test_mistakes_of_all_mistakes(client, env):
    u = env.make_user('amagain')
    env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1, '2': 1, '3': 1})
    env.unlock(u)
    _login(client, u)
    url = f'/test/{env.test.id}/all-mistakes?order=mistakes'
    ent = lambda: svc.entitlements(u)[env.test.id]
    assert svc.again(u.id, env.test, ent()) == (0, set()) and client.get(url).status_code == 302
    now = datetime.utcnow()
    env.add_result(u, {'1': 1, '2': 1, '3': 0}, when=now - timedelta(minutes=9), test_type='all_mistakes_test')
    assert svc.again(u.id, env.test, ent()) == (1, {'1', '2'}) and 'totalQuestions: 2' in client.get(url).get_data(as_text=True)
    env.add_result(u, {'1': 0, '2': 0, '3': 0}, when=now - timedelta(minutes=8), test_type='all_mistakes_wrong')          # does not count as one of the last runs
    env.add_result(u, {'1': 0, '2': 1, '3': 0}, when=now - timedelta(minutes=7), test_type='all_mistakes_mix')
    env.add_result(u, {'1': 0, '2': 1, '3': 0}, when=now - timedelta(minutes=6), test_type='all_mistakes_mix')          # the last two: only question 2
    assert svc.again(u.id, env.test, ent()) == (2, {'2'})
    svc.set_excluded(u.id, env.test, ent(), 2, True)
    row = svc.summary(u)[0]
    assert row['again_count'] == 0          # left out of solving
    assert client.get(url).status_code == 302          # nothing is left to ask
    svc.set_excluded(u.id, env.test, ent(), 2, False)
    page = client.get(url).get_data(as_text=True)          # which questions are asked is chosen only in Load
    assert 'totalQuestions: 1' in page and 'amChoose' not in page and 'MISTAKES_CHOICE' not in page and 'choose-questions.js' not in page
    for html in (page, client.get(f'/test/{env.test.id}/all-mistakes').get_data(as_text=True)):          # the header: how many are collected, the name in the label
        assert re.search(r'id="amTotal"[^>]*data-test-name="All Mistakes · AM Test">#3</span>', html) and 'test-hdr-type' not in html


def test_card_and_menu(client, env):
    u = env.make_user('amprog')
    env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1})
    env.unlock(u)
    _login(client, u)
    review, again = f'/all-mistakes/{env.test.id}/review', f'/test/{env.test.id}/all-mistakes?order=mistakes'
    card = client.get('/all-mistakes').get_data(as_text=True)
    assert review not in card and again not in card and 'First load your mistakes and solve them once' in card
    page = client.get(f'/test/{env.test.id}/all-mistakes').get_data(as_text=True)
    assert 'order=mix' not in page and review not in page and 'id="amChoose"' in page
    env.add_result(u, {'1': 1}, test_type='all_mistakes_test')
    assert again in client.get('/all-mistakes').get_data(as_text=True)


def test_choice_of_questions(client, env):
    u = env.make_user('amchoice')
    env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1, '2': 1})
    env.unlock(u)
    _login(client, u)
    page = lambda: client.get(f'/test/{env.test.id}/all-mistakes')
    send = lambda q, off: client.post(f'/all-mistakes/{env.test.id}/exclude', json={'question_id': q, 'excluded': off}).get_json()
    choice = lambda html: json.loads(re.search(r'MISTAKES_CHOICE = (.*);</script>', html).group(1))
    assert send(1, True)['included'] == 1 and send(2, True)['included'] == 0
    html = page().get_data(as_text=True)          # all of them, switched off
    assert 'id="amChoose"' in html and 'totalQuestions: 2' in html and choice(html) == {'order': [1, 2], 'off': [1, 2], 'hidden': []}
    assert send(1, False)['included'] == 1
    html = page().get_data(as_text=True)
    data = choice(html)
    assert 'totalQuestions: 1' in html and data['off'] == [2] and [q['id'] for q in data['hidden']] == [2] and data['hidden'][0]['options']


def test_start_without_mistakes_redirects_to_page(client, env):
    u = env.make_user('nomist')
    env.plan_grant(u, 'plus')
    env.unlock(u)
    _login(client, u)
    resp = client.get(f'/test/{env.test.id}/all-mistakes')
    assert resp.status_code == 302 and resp.headers['Location'].endswith('/all-mistakes')


def test_start_and_review_denied_for_a_code_without_it(client, env):
    u = env.make_user('startbasic')
    env.closed_grant(u)
    env.add_result(u, {'1': 1})
    _login(client, u)
    for path in (f'/test/{env.test.id}/all-mistakes', f'/all-mistakes/{env.test.id}/review'):
        resp = client.get(path)
        assert resp.status_code == 302 and resp.headers['Location'].endswith(f'/all-mistakes/{env.test.id}/unlock')
    assert _submit(client, env.test.id, {'1': 0}).status_code == 403


def test_review_page_shows_correct_answers(client, env):
    u = env.make_user('reviewer')
    env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1, '2': 1})
    env.unlock(u)
    _login(client, u)
    html = client.get(f'/all-mistakes/{env.test.id}/review').get_data(as_text=True)
    assert 'Q1' in html and 'Q2' in html and 'Q3' not in html and html.count('is-correct font-bold') == 2 and 'opt-label' in html
    assert 'id="prefsPanel"' in html and 'Review mode' in html   # същият вид и настройки за четене като страницата на теста


# ---------- такса и квота (активен абонамент) ----------

def test_every_solve_costs_one_credit(client, env):
    u = env.make_user('credit')
    g = env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1})
    env.unlock(u)
    _login(client, u)
    before = _used_credits(u, env, g)
    for answers in ({'1': 0}, {'2': 0}):
        assert _submit(client, env.test.id, answers).status_code == 200
    assert _used_credits(u, env, g) == before + 2
    assert PlanGrant.query.get(g.id).tests_used == 2
    assert f'<b>{50 - before - 2}</b>/50<' in client.get('/dashboard').get_data(as_text=True)


def test_all_mistakes_blocked_when_quota_exhausted(db, client, env):
    u = env.make_user('exhausted')
    g = env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1})
    env.unlock(u)
    g.quota = _used_credits(u, env, g)
    db.session.commit()
    _login(client, u)
    resp = client.get(f'/test/{env.test.id}/all-mistakes')
    assert resp.status_code == 302 and 'quota_exceeded' in resp.headers['Location']
    blocked = _submit(client, env.test.id, {'1': 0})
    assert blocked.status_code == 403 and blocked.get_json()['error'] == 'quota_exceeded'


def test_submit_all_mistakes_rejected_for_basic(client, env):
    u = env.make_user('subbasic')
    env.plan_grant(u, 'basic')
    _login(client, u)
    assert _submit(client, env.test.id, {'1': 0}).status_code == 403
    assert TestResult.query.filter_by(user_id=u.id, test_type='all_mistakes').count() == 0


# ---------- изтекъл абонамент: преглед, оферта, плащане ----------

def _expired_plus(db, env, name):
    u = env.make_user(name)
    g = env.plan_grant(u, 'plus', started=datetime.utcnow() - timedelta(days=20))
    env.add_result(u, {'1': 1, '2': 1}, when=datetime.utcnow() - timedelta(days=15))
    env.unlock(u, when=datetime.utcnow() - timedelta(days=14))
    _expire(db, g, 3)
    return u, g


def test_review_mode_can_view_but_solving_goes_to_offer(db, client, env):
    u, _g = _expired_plus(db, env, 'reviewmode')
    _login(client, u)
    assert client.get(f'/all-mistakes/{env.test.id}/review').status_code == 200
    page = client.get('/all-mistakes').get_data(as_text=True)
    assert 'Subscription ended' in page and f'/all-mistakes/{env.test.id}/review' in page
    resp = client.get(f'/test/{env.test.id}/all-mistakes')
    assert resp.status_code == 302 and resp.headers['Location'].endswith(f'/all-mistakes/{env.test.id}/unlock')
    assert _submit(client, env.test.id, {'1': 0}).get_json()['error'] == 'purchase_required'


def test_offer_page_uses_config_numbers(db, client, env):
    u, _g = _expired_plus(db, env, 'offerpage')
    _login(client, u)
    html = client.get(f'/all-mistakes/{env.test.id}/unlock').get_data(as_text=True)
    cfg = svc.ALL_MISTAKES
    assert f"{cfg['price']:.2f}" in html and f"{cfg['tests_quota']} solves" in html and f"{cfg['days']} days" in html


def test_offer_not_available_for_active_plan_with_feature(client, env):
    active = env.make_user('offeractive')
    env.plan_grant(active, 'plus')
    _login(client, active)
    resp = client.get(f'/all-mistakes/{env.test.id}/unlock')
    assert resp.status_code == 302 and resp.headers['Location'].endswith('/all-mistakes')


def test_offer_page_and_purchase_opens_without_ten_runs(db, client, env):
    u = env.make_user('basicbuy')
    env.closed_grant(u)
    env.add_result(u, {'1': 1})
    _login(client, u)
    assert passes.can_buy(u, env.test.id)
    html = client.get(f'/all-mistakes/{env.test.id}/unlock').get_data(as_text=True)
    # only the warning and OK: no price, no text under the title
    popup = html[html.index('id="amUnlockModal"'):html.index('js/all-mistakes-unlock.js')]
    assert 'not included in this plan' in popup and '>OK</a>' in popup
    assert 'Unlock for' not in popup and 'am-price' not in popup and 'auth-subtitle' not in popup and 'Just view answers' not in popup
    assert 'id="amUnlockModal"' in html and 'auth-panel narrow center' in html
    passes.grant_pass(u, env.test.id)
    db.session.commit()
    ent = svc.entitlements(u)[env.test.id]
    assert ent['mode'] == 'pass' and svc.is_open(u.id, env.test.id, ent)   # платил е - без 10-те решени
    assert client.get(f'/all-mistakes/{env.test.id}/review').status_code == 200
    page = client.get('/all-mistakes').get_data(as_text=True)
    assert f'/test/{env.test.id}/all-mistakes' in page and 'left</span>' in page
    resp = _submit(client, env.test.id, {'1': 0})
    assert resp.status_code == 200


def test_checkout_redirects_to_stripe_url(db, client, env, monkeypatch):
    u, _g = _expired_plus(db, env, 'checkoutuser')
    seen = {}

    def fake(user, test_id, success, cancel):
        seen.update(user=user.id, test=test_id, success=success)
        return 'https://stripe.test/pay'
    monkeypatch.setattr(passes, 'create_checkout', fake)
    _login(client, u)
    resp = client.post(f'/all-mistakes/{env.test.id}/checkout')
    assert resp.status_code == 302 and resp.headers['Location'] == 'https://stripe.test/pay'
    assert seen['test'] == env.test.id and '{CHECKOUT_SESSION_ID}' in seen['success']


def test_checkout_denied_when_not_eligible(client, env, monkeypatch):
    u = env.make_user('checkoutdenied')
    env.plan_grant(u, 'plus')   # активен абонамент - не се купува
    monkeypatch.setattr(passes, 'create_checkout', lambda *a: pytest.fail('must not reach Stripe'))
    _login(client, u)
    assert client.post(f'/all-mistakes/{env.test.id}/checkout').status_code == 302


def _paid_session(user, test_id, session_id='cs_test_1'):
    return {'id': session_id, 'payment_intent': 'pi_1', 'payment_status': 'paid',
            'metadata': {'user_id': str(user.id), 'plan_name': 'all_mistakes', 'test_id': str(test_id)}}


def test_stripe_payment_grants_pass_once(db, env, monkeypatch):
    from app.services import stripe as stripe_service
    monkeypatch.setattr(stripe_service, '_get_stripe_fee_and_net', lambda pi: (0.0, 0.0))
    u, _g = _expired_plus(db, env, 'paid')
    ok, _msg = stripe_service._handle_checkout_completed(_paid_session(u, env.test.id))
    assert ok
    p = AllMistakesPass.query.filter_by(user_id=u.id).one()
    assert p.test_id == env.test.id and p.quota == svc.ALL_MISTAKES['tests_quota']
    assert (p.expires_at - p.activated_at).days == svc.ALL_MISTAKES['days']
    pay = Payment.query.filter_by(user_id=u.id).one()
    assert pay.plan == 'all_mistakes' and pay.amount == svc.ALL_MISTAKES['price'] and p.payment_id == pay.id
    stripe_service._handle_checkout_completed(_paid_session(u, env.test.id))     # повторен webhook
    assert AllMistakesPass.query.filter_by(user_id=u.id).count() == 1


def test_paid_pass_allows_solving_with_own_counter(db, client, env):
    u, g = _expired_plus(db, env, 'solvepass')
    passes.grant_pass(u, env.test.id)
    db.session.commit()
    _login(client, u)
    assert client.get(f'/test/{env.test.id}/all-mistakes').status_code == 200
    used_before = _used_credits(u, env, g)
    assert _submit(client, env.test.id, {'1': 0}).status_code == 200
    assert _submit(client, env.test.id, {'2': 0}).status_code == 200
    ent = svc.entitlements(u)[env.test.id]
    assert svc.pass_runs_used(u.id, ent['pass_']) == 2
    assert PlanGrant.query.get(g.id).tests_used == 0                       # квотата на плана не се пипа
    page = client.get('/all-mistakes').get_data(as_text=True)
    assert f"{svc.ALL_MISTAKES['tests_quota'] - 2}/{svc.ALL_MISTAKES['tests_quota']} left" in page
    assert used_before >= 0


def test_pass_blocked_when_its_quota_is_used(db, client, env):
    u, _g = _expired_plus(db, env, 'passfull')
    p = passes.grant_pass(u, env.test.id)
    p.quota = 1
    db.session.commit()
    _login(client, u)
    assert _submit(client, env.test.id, {'1': 0}).status_code == 200
    blocked = _submit(client, env.test.id, {'2': 0})
    assert blocked.status_code == 403 and blocked.get_json()['error'] == 'quota_exceeded'
    resp = client.get(f'/test/{env.test.id}/all-mistakes')
    assert resp.status_code == 302 and resp.headers['Location'].endswith('/all-mistakes')


def test_purchased_page_verifies_session_and_redirects(db, client, env, monkeypatch):
    from app.services import stripe as stripe_service
    u, _g = _expired_plus(db, env, 'purchasedpage')
    monkeypatch.setattr(stripe_service, 'verify_and_grant_checkout_session', lambda sid: (True, 'ok'))
    _login(client, u)
    resp = client.get('/all-mistakes/purchased?session_id=cs_x')
    assert resp.status_code == 302 and resp.headers['Location'].endswith('/all-mistakes')


# ---------- останало ----------

def test_result_review_label_for_all_mistakes(client, env):
    u = env.make_user('revlabel')
    env.plan_grant(u, 'plus')
    r = env.add_result(u, {'1': 1}, test_type='all_mistakes')
    _login(client, u)
    assert 'All Mistakes' in client.get(f'/result/{r.id}').get_data(as_text=True)


def test_page_has_no_text_above_the_cards(client, env):
    u = env.make_user('rulestext')
    env.plan_grant(u, 'plus')
    _login(client, u)
    html = client.get('/all-mistakes').get_data(as_text=True)
    assert 'dash-testrow' in html and 'am-intro' not in html and 'uses 1 test credit' not in html


def test_apply_promo_flags_copies_only_for_promo_grant():
    promo = PromoCode(code='X', client_name='c', all_mistakes=True)
    pg, gg = PromoGrant(), GoldGrant()
    svc.apply_promo_flags(pg, promo)
    svc.apply_promo_flags(gg, promo)
    assert pg.all_mistakes is True and not hasattr(gg, 'all_mistakes')


PROMO_NUMBERS = {'duration_days': '30', 'activation_window_days': '30', 'topics_allowed': '1', 'tests_quota_override': '50',
                 'price': '10', 'access_type': 'Regular tests', 'usage_limit_type': 'single'}


def test_admin_creates_promo_with_flag(client, db, admin_user):
    client.post('/login', data={'email': 'admin@test.bg', 'password': 'Admin123'}, headers=AJAX)
    resp = client.post('/admin/promos/create', data={**PROMO_NUMBERS, 'client_name': 'ACME', 'all_mistakes': '1'})
    code = resp.get_json()['code']
    assert PromoCode.query.filter_by(code=code).one().all_mistakes is True
    resp = client.post('/admin/promos/create', data={**PROMO_NUMBERS, 'client_name': 'ACME2', 'all_mistakes': '0'})
    assert PromoCode.query.filter_by(code=resp.get_json()['code']).one().all_mistakes is False
    PromoCode.query.filter(PromoCode.client_name.in_(['ACME', 'ACME2'])).delete(synchronize_session=False)
    db.session.commit()


def test_migration_adds_all_mistakes_columns(tmp_path):
    from flask import Flask
    from flask_sqlalchemy import SQLAlchemy
    from sqlalchemy import inspect, text
    from app.services.promo_schema import migrate_promo_all_mistakes
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{tmp_path}/old.db'
    local_db = SQLAlchemy(app)
    with app.app_context():
        with local_db.engine.connect() as conn:
            conn.execute(text('CREATE TABLE promo_code (id INTEGER PRIMARY KEY)'))
            conn.execute(text('CREATE TABLE promo_grant (id INTEGER PRIMARY KEY)'))
            conn.commit()
        migrate_promo_all_mistakes(app, local_db, inspect(local_db.engine))
        migrate_promo_all_mistakes(app, local_db, inspect(local_db.engine))  # повторно - без грешка
        for table in ('promo_code', 'promo_grant'):
            assert 'all_mistakes' in {c['name'] for c in inspect(local_db.engine).get_columns(table)}


def test_test_page_has_header_and_bottom_check_buttons(client, env):
    u = env.make_user('bottomchk')
    env.plan_grant(u, 'plus')
    _login(client, u)
    html = client.get(f'/test/{env.test.id}').get_data(as_text=True)
    assert html.count("data-on-click='[[\"submitTest\"]]'") == 3      # горе, долу и в лентата на режима „един въпрос"
    assert 'id="submitBtn"' in html and 'id="submitBtnBottom"' in html and 'css/test-page.css' in html


def test_exactly_two_runs_unlock(client, env):
    """1 решен (Test) - заключено; вторият (Mix) отключва."""
    assert svc.ALL_MISTAKES['unlock_tests'] == 2
    u = env.make_user('twomixed')
    env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1}, test_type='test')
    start = svc.entitlements(u)[env.test.id]['start']
    assert svc.unlock_progress(u.id, env.test.id, start) == (1, 2)
    _login(client, u)
    assert client.get(f'/test/{env.test.id}/all-mistakes').status_code == 302
    env.add_result(u, {'1': 1}, test_type='mix')
    assert svc.is_unlocked(u.id, env.test.id, start)
    assert client.get(f'/test/{env.test.id}/all-mistakes').status_code == 200


def test_shared_reading_prefs_panel_still_on_test_and_result_pages(client, db, basic_user):
    """Панелът за настройки е извлечен в споделен partial - трябва да е на тест страницата."""
    from app.models.test import Test as T
    t = T.query.first()
    client.post('/login', data={'email': basic_user.email, 'password': 'Test123'}, headers=AJAX)
    html = client.get(f'/test/{t.id}').get_data(as_text=True)
    assert 'id="prefsPanel"' in html and 'Reset all settings' in html


def test_review_no_check_icon_no_shuffle_has_exclude(client, env):
    u = env.make_user('revtools')
    env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1, '2': 0, '3': 1})
    env.unlock(u)
    _login(client, u)
    html = client.get(f'/all-mistakes/{env.test.id}/review').get_data(as_text=True)
    assert 'fa-circle-check' not in html
    assert html.count('js-am-exclude') == 2 and 'id="amShowAll"' in html


def test_exclude_question_removes_it_from_solving_only(client, env):
    u = env.make_user('exclsolve')
    env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1, '2': 0, '3': 1})
    env.unlock(u)
    _login(client, u)
    url = f'/all-mistakes/{env.test.id}/exclude'
    r = client.post(url, json={'question_id': '1', 'excluded': True})
    assert r.get_json() == {'success': True, 'included': 1, 'total': 2}
    start = client.get(f'/test/{env.test.id}/all-mistakes').get_data(as_text=True)
    assert 'totalQuestions: 1' in start
    assert 'id="amChoose"' in start and 'choose-questions.js' in start
    review = client.get(f'/all-mistakes/{env.test.id}/review').get_data(as_text=True)
    assert review.count('am-q--off') >= 1 and 'qbox_1' in review
    r = client.post(url, json={'question_id': '1', 'excluded': False})
    assert r.get_json()['included'] == 2


def test_exclude_denied_for_basic(client, env):
    u = env.make_user('exclbasic')
    env.plan_grant(u, 'basic')
    _login(client, u)
    r = client.post(f'/all-mistakes/{env.test.id}/exclude', json={'question_id': '1', 'excluded': True})
    assert r.status_code in (302, 403)


def test_paid_pass_sends_english_emails_and_shows_in_admin(client, db, env, admin_user, monkeypatch):
    from app.services import stripe as stripe_service
    from app.services import email as email_service
    sent = []
    monkeypatch.setattr(email_service, '_brevo_send', lambda to, subj, text, html=None: sent.append((to, subj, text, html)) or True)
    monkeypatch.setattr(stripe_service, '_get_stripe_fee_and_net', lambda pi: (0.0, 0.0))
    u, _g = _expired_plus(db, env, 'emailpass')
    other = env.make_user('plainplus')
    env.plan_grant(other, 'plus')
    db.session.add(Payment(user_id=other.id, plan='plus', amount=9.0, paid_at=datetime.utcnow()))
    db.session.commit()   # админ списъкът трябва да рендерира Basic/Plus и AM редове заедно
    assert stripe_service._handle_checkout_completed(_paid_session(u, env.test.id, 'cs_mail'))[0]
    to_user = [m for m in sent if m[0] == u.email][0]
    assert 'All Mistakes access is active' in to_user[1] and 'MARADTEST.COM' in to_user[3] and 'AM Test' in to_user[2]
    assert not any(ord(ch) > 0x400 and ord(ch) < 0x500 for m in sent for ch in (m[1] + m[2] + (m[3] or '')))
    assert any('[Payment]' in m[1] and 'All Mistakes' in m[1] for m in sent)

    # админ списък: ред "All Mistakes" от датата на плащането до края на достъпа
    client.post('/login', data={'email': admin_user.email, 'password': 'Admin123'}, headers={'X-Requested-With': 'XMLHttpRequest'})
    resp = client.get('/admin/promos')
    page = resp.get_data(as_text=True)
    assert '&#34;test_title&#34;: &#34;AM Test&#34;' in page and u.email in page and '>\n                                AM\n' in page
    pay = Payment.query.filter_by(user_id=u.id, plan='all_mistakes').one()
    assert client.post(f'/admin/payments/{pay.id}/delete').get_json()['success']
    db.session.expire_all()
    assert '&#34;test_title&#34;: &#34;AM Test&#34;' not in client.get('/admin/promos').get_data(as_text=True)
    assert AllMistakesPass.query.filter_by(user_id=u.id).one().expires_at <= datetime.utcnow()


def test_gold_and_plan_emails_take_durations_from_config(monkeypatch):
    from app.services import email as email_service
    from app.services.plans import PLANS
    sent = []
    monkeypatch.setattr(email_service, '_brevo_send', lambda to, subj, text, html=None: sent.append((subj, text, html or '')) or True)
    email_service.send_gold_promo_codes('a@x.t', 'Ann', ['C1', 'C2', 'C3'], datetime(2026, 11, 4))
    email_service.send_shared_promo_code('b@x.t', 'Ann', 'C1', datetime(2026, 11, 4))
    email_service.send_plan_activated('a@x.t', 'Ann', 'plus')
    word = f"{PLANS['gold']['months']} months"
    assert f'{word} with all tests of one department' in sent[0][2] and "received 3 promo codes" in sent[0][2]
    assert f'{word} of full access' in sent[1][2]
    assert f"{PLANS['plus']['months']} months" in sent[2][0] and 'Deck or Engine' in sent[2][1] and 'Deck or Engine' in sent[2][2]


def test_admin_promo_requires_numbers_instead_of_guessing(client, db, admin_user):
    client.post('/login', data={'email': 'admin@test.bg', 'password': 'Admin123'}, headers=AJAX)
    resp = client.post('/admin/promos/create', data={'client_name': 'ACME', 'duration_days': ''})
    assert resp.status_code == 400 and not resp.get_json()['success']
    assert PromoCode.query.filter_by(client_name='ACME').count() == 0
    resp = client.post('/admin/promos/create', data={**PROMO_NUMBERS, 'client_name': 'ACME', 'usage_limit_type': 'custom'})
    assert resp.status_code == 400


def test_price_depends_on_case_and_popup_style(db, client, env, monkeypatch):
    # Basic (offer) pays price_offer; expired Plus/Gold (review) pays the renewal price
    u, _g = _expired_plus(db, env, 'pricecase')
    _login(client, u)
    html = client.get(f'/all-mistakes/{env.test.id}/unlock').get_data(as_text=True)
    assert f"Unlock for {ALL_MISTAKES['price']:.2f}" in html and 'amUnlockModal' in html
    assert passes.price_for('offer') == ALL_MISTAKES['price_offer'] != passes.price_for('renew') == ALL_MISTAKES['price']


def test_offer_payment_records_offer_price(db, env, monkeypatch):
    from app.services import stripe as stripe_service
    monkeypatch.setattr(stripe_service, '_get_stripe_fee_and_net', lambda pi: (0.0, 0.0))
    u = env.make_user('offerpaid')
    sess = _paid_session(u, env.test.id, 'cs_offer')
    sess['metadata']['am_kind'] = 'offer'
    ok, _m = stripe_service._handle_checkout_completed(sess)
    assert ok and Payment.query.filter_by(user_id=u.id).one().amount == ALL_MISTAKES['price_offer']


def test_cards_have_load_and_mistakes(client, env):
    """One card for the department: no code, no plan, no number of questions; every test with its mistakes, Load and Mistakes (wrong again)."""
    u = env.make_user('likehome')
    env.plan_grant(u, 'plus')
    env.add_result(u, {'1': 1, '2': 1, '3': 0})
    env.unlock(u)
    _login(client, u)
    html = client.get('/all-mistakes').get_data(as_text=True)
    main = html[html.index('am-main'):html.index('amLockedModal')]
    assert not any(x in main for x in ('dash-sub-code', 'dash-plan-label', 'dash-testcard', ' questions<')) and '<meter' not in html
    assert main.count('dash-dept-head') == 1 and re.search(r'class="am-mistakes" data-tip-below="Mistakes collected from the start: 2">#2<', main)
    assert html.count('dash-action-btn ') == 2 and 'order=mix' not in html          # Load, Mistakes; the order is chosen in the test
    assert '> Load</a>' in html and '> Test</' not in html and '> Mix</' not in html
    ordered = client.get(f'/test/{env.test.id}/all-mistakes').get_data(as_text=True)
    mixed = client.get(f'/test/{env.test.id}/all-mistakes?order=mix').get_data(as_text=True)
    assert 'isShuffleJs: false' in ordered and 'isShuffleJs: true' in mixed


def test_order_of_load_is_a_setting_inside_the_test(client, env):
    """Reading settings of Load: by number (default) or shuffled; kept in the account. Mistakes is always shuffled and has no such setting."""
    u = env.make_user('orderset')
    from app.extensions import db
    from app.models.all_mistakes_exclusion import AllMistakesExclusion
    AllMistakesExclusion.query.filter_by(user_id=u.id).delete()          # left by a deleted user with the same id (SQLite)
    db.session.commit()
    env.plan_grant(u, 'plus')
    env.unlock(u)
    env.add_result(u, {'1': 1, '2': 1, '3': 1})
    env.add_result(u, {'1': 1, '2': 1, '3': 1}, test_type='all_mistakes_test')
    _login(client, u)
    load, wrong = f'/test/{env.test.id}/all-mistakes', f'/test/{env.test.id}/all-mistakes?order=mistakes'
    ids = lambda html: [q['id'] for q in json.loads(re.search(r'allQuestions: (.*),\n', html).group(1))]
    html = client.get(load).get_data(as_text=True)
    assert html.count('data-pref-switch="mistakes_order"') == 1 and 'js/question-order.js' in html and ids(html) == [1, 2, 3]
    other = client.get(wrong).get_data(as_text=True)
    assert 'data-pref-switch="mistakes_order"' not in other and 'js/question-order.js' not in other
    client.post('/api/test-preferences', json={'mistakes_order': 'nonsense'})
    assert client.get('/api/test-preferences').get_json()['mistakes_order'] == 'order'
    client.post('/api/test-preferences', json={'mistakes_order': 'mix'})
    assert client.get('/api/test-preferences').get_json()['mistakes_order'] == 'mix'
    orders = {tuple(ids(client.get(load).get_data(as_text=True))) for _ in range(30)}
    assert len(orders) > 1 and all(sorted(o) == [1, 2, 3] for o in orders)
    assert "testType: 'all_mistakes_test'" in client.get(load).get_data(as_text=True)
    assert html.count('href="/all-mistakes" data-back') == 4 and 'href="/dashboard"' not in html and 'js/last-page.js' in html          # leaving goes back here
    client.post('/api/test-preferences', json={'reset': True})
    assert ids(client.get(load).get_data(as_text=True)) == [1, 2, 3]
