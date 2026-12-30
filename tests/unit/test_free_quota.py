"""Free plan: 30 simulator runs over 30 days, max 1 per day; the 30th run exhausts the quota."""
import pytest
from datetime import datetime, timedelta
from app.models.result import TestResult
from app.permissions.roles import user_can_access_simulator
from app.services.plans import FREE_PLAN


@pytest.fixture(autouse=True)
def _cleanup_results(db, free_user, regular_test):
    yield
    TestResult.query.filter_by(user_id=free_user.id).delete()
    db.session.commit()


def _select(db, user, test):
    user.library_test_id = test.id
    user.library_selected_at = datetime.utcnow() - timedelta(days=5)
    db.session.commit()


def _add_results(db, user, test, n):
    for i in range(n):
        db.session.add(TestResult(user_id=user.id, test_id=test.id, score=1, total=1, percent=100,
                                  passed=True, answers_json='{}', test_type='simulator',
                                  taken_at=datetime.utcnow() - timedelta(days=2, minutes=i)))
    db.session.commit()


def test_quota_is_30_and_counts_simulators(db, free_user, regular_test):
    _select(db, free_user, regular_test)
    assert FREE_PLAN['tests_quota'] == 30
    assert free_user.library_quota_remaining() == 30
    _add_results(db, free_user, regular_test, 3)
    assert free_user.library_quota_remaining() == 27


def test_simulator_allowed_until_quota_used(db, free_user, regular_test):
    _select(db, free_user, regular_test)
    _add_results(db, free_user, regular_test, 29)
    assert user_can_access_simulator(free_user, regular_test.id)[0] is True
    _add_results(db, free_user, regular_test, 1)
    allowed, reason = user_can_access_simulator(free_user, regular_test.id)
    assert allowed is False and 'Free plan' in reason


def test_daily_limit_still_applies(db, free_user, regular_test):
    _select(db, free_user, regular_test)
    free_user.library_last_simulator_at = datetime.utcnow()
    _add_results(db, free_user, regular_test, 0)
    db.session.add(TestResult(user_id=free_user.id, test_id=regular_test.id, score=1, total=1, percent=100,
                              passed=True, answers_json='{}', test_type='simulator', taken_at=datetime.utcnow()))
    db.session.commit()
    allowed, reason = user_can_access_simulator(free_user, regular_test.id)
    assert allowed is False and 'today' in reason


def test_dashboard_free_card_shows_30_of_30(db, free_user, regular_test, app):
    _select(db, free_user, regular_test)
    c = app.test_client()
    with c.session_transaction() as s:
        s['user_id'] = free_user.id
    html = c.get('/dashboard').get_data(as_text=True)
    assert '<b>30</b>/30' in html
    _add_results(db, free_user, regular_test, 30)
    html = c.get('/dashboard').get_data(as_text=True)
    assert '<b>0</b>/30' in html and 'All tests used.' in html
    r = c.get(f'/test/{regular_test.id}/simulator')
    assert r.status_code == 302 and 'quota_exceeded=1' in r.headers['Location']
