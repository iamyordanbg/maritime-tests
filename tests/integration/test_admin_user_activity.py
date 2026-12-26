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


def _event(user, started, minutes):
    _db.session.add(LoginEvent(user_id=user.id, device_id='d', slot='computer', ip='1.1.1.1',
                               created_at=started, last_seen_at=started + timedelta(minutes=minutes)))
    _db.session.commit()


def test_ago_text_steps():
    assert ago_text(NOW - timedelta(seconds=30), NOW) == 'just now'
    assert ago_text(NOW - timedelta(minutes=5), NOW) == '5 min ago'
    assert ago_text(NOW - timedelta(hours=3), NOW) == '3 h ago'
    assert ago_text(NOW - timedelta(days=2, hours=5), NOW) == '2 d ago'


def test_user_without_any_visit_shows_dashes(db, free_user):
    a = activity_for([free_user.id], NOW)[free_user.id]
    assert a == {'seen_at': '—', 'seen_ago': '', 'average': '—'}


def test_average_is_the_mean_visit_length_and_last_seen_is_the_latest_activity(db, free_user):
    _event(free_user, NOW - timedelta(days=3), 10)      # 10 min
    _event(free_user, NOW - timedelta(hours=2), 30)     # 30 min, ended 1.5 h ago
    a = activity_for([free_user.id], NOW)[free_user.id]
    assert a['average'] == '20 min'
    assert a['seen_at'] == (NOW - timedelta(minutes=90)).strftime('%d.%m.%Y %H:%M')
    assert a['seen_ago'] == '1 h ago'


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
    _event(free_user, datetime.utcnow() - timedelta(minutes=40), 15)
    c = app.test_client()
    with c.session_transaction() as s:
        s['user_id'] = admin_user.id; s['is_admin'] = True
    html = c.get('/admin/users').get_data(as_text=True)
    assert '>Last seen<' in html and '>Avg. time<' in html and '>Rank<' not in html
    assert 'data-label="Last seen"' in html and 'data-label="Avg. time"' in html
    assert '15 min' in html and 'min ago' in html
    assert 'Average length of a visit' in html
