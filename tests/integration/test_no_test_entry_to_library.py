"""Entering the app with no chosen test leads to the Library; Home inside the app stays reachable and shows only "Open Library" on phones."""
import json
from datetime import datetime, timedelta
import pytest
from werkzeug.security import generate_password_hash
from app.extensions import db
from app.models.user import User
from app.models.test import Test

DIRECT = {'Sec-Fetch-Site': 'none'}


@pytest.fixture
def world(app):
    with app.app_context():
        u = User(name="Entry User", email="entry@test.bg", password=generate_password_hash("Test123"),
                 plan="free", is_active=False, email_verified=True)
        qs = json.dumps([{"id": 1, "question": "Q", "options": [{"text": "A", "isCorrect": True}, {"text": "B"}]}])
        t = Test(title="EntryT", level="Operational Level", category="deck", is_demo=False, questions_json=qs, question_count=1)
        db.session.add_all([u, t]); db.session.commit()
        ids = (u.id, t.id)
    yield ids
    with app.app_context():
        User.query.filter_by(id=ids[0]).delete()
        Test.query.filter_by(id=ids[1]).delete()
        db.session.commit()


def _client(app, uid):
    c = app.test_client()
    c.post('/login', data={'email': 'entry@test.bg', 'password': 'Test123'}, headers={'X-Requested-With': 'XMLHttpRequest'})
    return c


def _set(app, uid, **values):
    with app.app_context():
        u = db.session.get(User, uid)
        for k, v in values.items():
            setattr(u, k, v)
        db.session.commit()


def test_direct_open_without_test_goes_to_library(app, world):
    r = _client(app, world[0]).get('/dashboard', headers=DIRECT)
    assert r.status_code == 302 and r.headers['Location'].endswith('/library')


def test_in_app_home_and_popup_links_stay_on_dashboard(app, world):
    c = _client(app, world[0])
    home = c.get('/dashboard', headers={'Sec-Fetch-Site': 'same-origin'})
    assert home.status_code == 200
    assert 'dash-no-test' in home.get_data(as_text=True)
    assert c.get('/dashboard?quota_exceeded=1', headers=DIRECT).status_code == 200


def test_old_is_active_flag_does_not_skip_the_library(app, world):
    _set(app, world[0], is_active=True)
    c = _client(app, world[0])
    assert c.get('/').headers['Location'].endswith('/library')


def test_chosen_test_opens_the_dashboard(app, world):
    uid, tid = world
    _set(app, uid, library_test_id=tid, library_selected_at=datetime.utcnow() - timedelta(hours=1))
    r = _client(app, uid).get('/dashboard', headers=DIRECT)
    assert r.status_code == 200
    assert 'dash-no-test' not in r.get_data(as_text=True)


def test_history_without_results_shows_the_library_book(app, world):
    html = _client(app, world[0]).get('/history').get_data(as_text=True)
    assert 'history-empty' in html and 'library-cta' in html


def test_history_with_a_result_keeps_the_stats(app, world):
    from app.models.result import TestResult
    uid, tid = world
    c = _client(app, uid)
    with app.app_context():
        db.session.add(TestResult(user_id=uid, test_id=tid, score=1, total=1, percent=100, passed=True,
                                  test_type='test', taken_at=datetime.utcnow()))
        db.session.commit()
    try:
        html = c.get('/history').get_data(as_text=True)
        assert 'history-row' in html and 'history-empty' not in html and 'library-cta-box' not in html
        card = html.split('class="history-card-link"')[1].split('</a>')[0]
        assert 'openReviewLocked' in card.split('>')[0]          # Free plan: the card opens the subscription popup
        assert '100%' in card and '1/1' in card and 'history-mark--pass' in card
        assert 'class="history-card-link"' in html and '/result/' in html
    finally:
        with app.app_context():
            TestResult.query.filter_by(user_id=uid).delete()
            db.session.commit()


def test_history_without_results_but_with_a_test_only_says_so(app, world):
    uid, tid = world
    _set(app, uid, library_test_id=tid, library_selected_at=datetime.utcnow() - timedelta(hours=1))
    html = _client(app, uid).get('/history').get_data(as_text=True)
    assert 'class="history-none"' in html and 'library-cta-box' not in html
