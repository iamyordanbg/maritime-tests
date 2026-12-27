"""Admin Users table: "Last seen" (instead of Rank) and "Avg. time" (average length of a visit)."""
from datetime import datetime, timedelta

import pytest

from app.extensions import db as _db
from app.models.login_event import LoginEvent
from app.models.user import User
from app.services.user_activity import activity_for, ago_text

AJAX = {'X-Requested-With': 'XMLHttpRequest'}
NOW = datetime(2026, 12, 26, 12, 0, 0)


@pytest.fixture(autouse=True)
def clean_events(db):
    LoginEvent.query.delete()
    _db.session.commit()
    yield
    LoginEvent.query.delete()
    _db.session.commit()


def _event(user, started, minutes, active=None):
    """A visit that lasted `minutes` (first sign-in to last ping) with `active` minutes of real work (None = an old entry, never measured)."""
    _db.session.add(LoginEvent(user_id=user.id, device_id='d', slot='computer', ip='1.1.1.1',
                               created_at=started, last_seen_at=started + timedelta(minutes=minutes),
                               active_seconds=None if active is None else active * 60))
    _db.session.commit()


def test_ago_text_steps():
    assert ago_text(NOW - timedelta(seconds=30), NOW) == 'just now'
    assert ago_text(NOW - timedelta(minutes=5), NOW) == '5 min ago'
    assert ago_text(NOW - timedelta(hours=3), NOW) == '3 h ago'
    assert ago_text(NOW - timedelta(days=2, hours=5), NOW) == '2 d ago'


def test_user_without_any_visit_shows_dashes(db, free_user):
    a = activity_for([free_user.id], NOW)[free_user.id]
    assert a == {'seen_at': '—', 'seen_ago': '', 'average': '—'}


def test_average_is_the_mean_active_time_and_last_seen_is_the_latest_activity(db, free_user):
    _event(free_user, NOW - timedelta(days=3), 90, active=10)      # open for 90 min, 10 min of real work
    _event(free_user, NOW - timedelta(hours=2), 30, active=30)     # 30 min, ended 1.5 h ago
    _event(free_user, NOW - timedelta(days=5), 600)                # an old entry, active time never measured: not counted, not invented
    a = activity_for([free_user.id], NOW)[free_user.id]
    assert a['average'] == '20 min'
    assert a['seen_at'] == (NOW - timedelta(minutes=90)).strftime('%d.%m.%Y %H:%M')
    assert a['seen_ago'] == '1 h ago'


def test_only_old_visits_give_an_estimate_with_a_tilde(db, free_user):
    _event(free_user, NOW - timedelta(days=5), 20)                 # old entries: sign-in to last activity
    _event(free_user, NOW - timedelta(days=4), 40)
    a = activity_for([free_user.id], NOW)[free_user.id]
    assert a['average'] == '~30 min'


def test_measured_visits_are_never_mixed_with_estimates(db, free_user):
    _event(free_user, NOW - timedelta(days=5), 600)                # old, estimate would be 10 h
    _event(free_user, NOW - timedelta(hours=3), 60, active=15)
    a = activity_for([free_user.id], NOW)[free_user.id]
    assert a['average'] == '15 min'                                # exact, no tilde


def test_old_visit_without_any_ping_stays_a_dash(db, free_user):
    _db.session.add(LoginEvent(user_id=free_user.id, device_id='d', slot='computer', ip='1.1.1.1',
                               created_at=NOW - timedelta(days=2), last_seen_at=None, active_seconds=None))
    _db.session.commit()
    assert activity_for([free_user.id], NOW)[free_user.id]['average'] == '—'


def test_user_last_seen_column_wins_when_newer(db, free_user):
    _event(free_user, NOW - timedelta(days=1), 5)
    free_user.last_seen = NOW - timedelta(minutes=3)
    _db.session.commit()
    a = activity_for([free_user.id], NOW)[free_user.id]
    assert a['seen_ago'] == '3 min ago'
    free_user.last_seen = None
    _db.session.commit()


def test_ping_refreshes_last_seen_of_the_user_and_of_the_visit(app, db, basic_user):
    client = app.test_client()
    res = client.post('/login', data={'email': basic_user.email, 'password': 'Test123'}, headers=AJAX)
    assert res.get_json()['success']
    old = datetime.utcnow() - timedelta(days=1)
    User.query.filter_by(id=basic_user.id).update({'last_seen': old})
    _db.session.commit()
    assert client.get('/ping').status_code == 200
    _db.session.expire_all()
    assert User.query.get(basic_user.id).last_seen > old + timedelta(hours=12)


def test_admin_table_has_the_new_columns_and_no_rank(app, db, admin_user, free_user):
    _event(free_user, datetime.utcnow() - timedelta(minutes=40), 15, active=15)
    c = app.test_client()
    with c.session_transaction() as s:
        s['user_id'] = admin_user.id; s['is_admin'] = True
    html = c.get('/admin/users').get_data(as_text=True)
    assert '>Last seen<' in html and '>Avg. time<' in html and '>Rank<' not in html
    assert 'data-label="Last seen"' in html and 'data-label="Avg. time"' in html
    assert '15 min' in html and 'min ago' in html
    assert 'Average active time of a visit' in html


def test_active_time_counts_only_activity_pings_close_together(app, db, basic_user):
    from app.services.device_signals import ACTIVE_GAP_SECONDS
    client = app.test_client()
    assert client.post('/login', data={'email': basic_user.email, 'password': 'Test123'}, headers=AJAX).get_json()['success']
    ev = LoginEvent.query.filter_by(user_id=basic_user.id).order_by(LoginEvent.id.desc()).first()
    assert ev.active_seconds == 0 and ev.active_at is not None
    base = datetime.utcnow()

    def at(seconds_ago, path):
        LoginEvent.query.filter_by(id=ev.id).update({'active_at': base - timedelta(seconds=seconds_ago)})
        _db.session.commit()
        assert client.get(path).status_code == 200
        _db.session.expire_all()
        return LoginEvent.query.get(ev.id).active_seconds

    assert at(240, '/ping?active=1') in range(238, 245)                      # 4 min since the last activity: counted
    before = LoginEvent.query.get(ev.id).active_seconds
    assert at(ACTIVE_GAP_SECONDS + 600, '/ping?active=1') == before          # went away for 15 min: not counted
    again = LoginEvent.query.get(ev.id).active_seconds
    assert at(240, '/ping') == again                                         # an idle ping (nothing done) adds nothing
