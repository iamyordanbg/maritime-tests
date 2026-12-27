"""The administrator writes to all users; each user reads it in the Notifications pop-up."""
from datetime import datetime, timedelta
import pytest
from werkzeug.security import generate_password_hash
from app.extensions import db
from app.models.user import User
from app.models.announcement import Announcement, AnnouncementRead

AJAX = {'X-Requested-With': 'XMLHttpRequest'}


@pytest.fixture
def world(app):
    with app.app_context():
        pw = generate_password_hash('Test123')
        old = datetime.utcnow() - timedelta(days=2)
        a = User(name='A', email='ann-a@test.bg', password=pw, email_verified=True, created_at=old)
        boss = User(name='Boss', email='ann-boss@test.bg', password=pw, email_verified=True, is_admin=True, created_at=old)
        db.session.add_all([a, boss]); db.session.commit()
        ids = [a.id, boss.id]
    yield ids
    with app.app_context():
        AnnouncementRead.query.delete()
        Announcement.query.delete()
        User.query.filter(User.id.in_(ids)).delete()
        db.session.commit()


def _client(app, email):
    c = app.test_client()
    c.post('/login', data={'email': email, 'password': 'Test123'}, headers=AJAX)
    return c


def test_admin_sends_and_the_user_reads(app, world):
    boss, a = _client(app, 'ann-boss@test.bg'), _client(app, 'ann-a@test.bg')
    assert boss.post('/admin/announcements/create', data={'title': 'T', 'body': '<b>B</b>'}).get_json()['success']
    assert a.get('/notifications/unread').get_json()['count'] == 1
    item = a.get('/notifications').get_json()['items'][0]
    assert item['source'] == 'admin' and item['title'] == 'T' and item['is_read'] is False
    assert a.post(f"/notifications/announcements/{item['id']}/read").get_json()['ok']
    a.post(f"/notifications/announcements/{item['id']}/read")                         # twice is fine
    assert a.get('/notifications/unread').get_json()['count'] == 0
    page = boss.get('/admin/announcements').get_data(as_text=True)
    assert '&lt;b&gt;B&lt;/b&gt;' in page
    boss.post(f"/admin/announcements/{item['id']}/delete")
    assert a.get('/notifications').get_json()['items'] == []


def test_only_the_admin_can_send_and_empty_fields_are_refused(app, world):
    a, boss = _client(app, 'ann-a@test.bg'), _client(app, 'ann-boss@test.bg')
    assert a.post('/admin/announcements/create', data={'title': 'x', 'body': 'y'}).status_code == 302
    assert boss.post('/admin/announcements/create', data={'title': ' ', 'body': 'y'}).status_code == 400
    with app.app_context():
        assert Announcement.query.count() == 0


def test_messages_sent_before_the_account_are_not_shown(app, world):
    with app.app_context():
        db.session.add(Announcement(title='old', body='x', created_at=datetime.utcnow() - timedelta(days=9)))
        db.session.commit()
    assert _client(app, 'ann-a@test.bg').get('/notifications/unread').get_json()['count'] == 0
