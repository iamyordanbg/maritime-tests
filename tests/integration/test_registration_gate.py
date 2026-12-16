"""Temporary stop for new sign-ups + unknown test levels are errors, not a guessed section."""
import logging
import pytest
from app.models.user import User
from app.models.test import Test
from app.services import registration_gate
from tests.integration.test_option_images import _xlsx, _login_admin


@pytest.fixture
def paused(monkeypatch):
    monkeypatch.setattr(registration_gate, 'REGISTRATIONS_PAUSED', True)


def test_landing_has_maintenance_popup_and_flag_when_paused(client, paused):
    html = client.get('/en').get_data(as_text=True)
    assert 'window.REG_PAUSED = true' in html
    assert 'id="maintenanceModal"' in html and 'Temporary maintenance' in html
    assert 'new subscriptions are paused' in html
    bg = client.get('/').get_data(as_text=True)               # the Bulgarian landing: the popup is fully Bulgarian
    assert 'Временна профилактика' in bg and 'новите абонаменти са спрени' in bg
    assert 'Temporary maintenance' not in bg and 'new subscriptions are paused' not in bg


def test_flag_is_false_when_open(client):
    assert 'window.REG_PAUSED = false' in client.get('/').get_data(as_text=True)


def test_register_post_is_refused_and_creates_no_user(db, client, paused):
    r = client.post('/register', data={'email': 'late@test.bg', 'password': 'abc12345'})
    assert r.status_code == 403 and r.get_json()['success'] is False
    assert User.query.filter_by(email='late@test.bg').first() is None


def test_google_new_account_is_not_created_when_paused(db, client, paused, monkeypatch):
    import importlib
    auth_routes = importlib.import_module('app.routes.auth')   # app.routes.auth the name is the Blueprint

    class Resp:
        ok = True
        def json(self):
            return {'access_token': 'x', 'email': 'gnew@test.bg', 'name': 'G New', 'sub': '123'}

    monkeypatch.setattr(auth_routes.http_requests, 'post', lambda *a, **k: Resp())
    monkeypatch.setattr(auth_routes.http_requests, 'get', lambda *a, **k: Resp())
    r = client.get('/auth/google/callback?code=abc')
    assert r.status_code == 302 and 'register=1' in r.headers['Location']
    assert User.query.filter_by(email='gnew@test.bg').first() is None


def test_existing_user_can_still_log_in_when_paused(db, basic_user, client, paused):
    r = client.post('/login', data={'email': 'basic@test.bg', 'password': 'Test123'},
                    headers={'X-Requested-With': 'XMLHttpRequest'})
    assert r.status_code == 200 and r.get_json()['success']


def test_upload_and_edit_refuse_an_unknown_level(db, admin_user, app):
    c = _login_admin(app, admin_user)
    r = c.post('/admin/tests/upload', data={'file': (_xlsx(), 'x.xlsx'), 'title': 'LvlX', 'category': 'deck',
                                            'level': 'Captain Level', 'tonnage': 'over_500', 'administration': 'BG'},
               content_type='multipart/form-data')
    assert r.status_code == 400 and Test.query.filter_by(title='LvlX').count() == 0


def test_edit_refuses_an_unknown_level(db, admin_user, basic_user, app):
    c = _login_admin(app, admin_user)
    t = Test.query.filter_by(title='Fixture Test').one()
    assert c.post(f'/admin/tests/{t.id}/update-info', json={'title': t.title, 'level': 'Nope'}).status_code == 400
    assert Test.query.get(t.id).level == 'Operational Level'


def test_library_hides_and_logs_a_test_with_unknown_level(db, basic_user, client, caplog):
    t = Test.query.filter_by(title='Fixture Test').one()
    t.level = 'Mystery Level'
    db.session.commit()
    client.post('/login', data={'email': 'basic@test.bg', 'password': 'Test123'},
                headers={'X-Requested-With': 'XMLHttpRequest'})
    with caplog.at_level(logging.ERROR):
        html = client.get('/library').get_data(as_text=True)
    assert 'Fixture Test' not in html.split('window.TESTS')[1].split('window.LIB')[0]
    assert any('unknown level' in r.getMessage() for r in caplog.records)


def _google_signup(client, monkeypatch, email, verified):
    import importlib
    auth_routes = importlib.import_module('app.routes.auth')

    class Resp:
        ok = True
        def json(self):
            return {'access_token': 'x', 'email': email, 'name': 'G New', 'sub': '123', 'email_verified': verified}

    monkeypatch.setattr(auth_routes.http_requests, 'post', lambda *a, **k: Resp())
    monkeypatch.setattr(auth_routes.http_requests, 'get', lambda *a, **k: Resp())
    return client.get('/auth/google/callback?code=abc')


def test_new_google_account_is_email_verified_when_google_confirms_the_address(db, client, monkeypatch):
    r = _google_signup(client, monkeypatch, 'gok@test.bg', True)
    assert r.status_code == 302
    u = User.query.filter_by(email='gok@test.bg').one()
    assert u.email_verified is True
    db.session.delete(u); db.session.commit()


def test_new_google_account_stays_unverified_when_google_does_not_confirm(db, client, monkeypatch):
    _google_signup(client, monkeypatch, 'gno@test.bg', False)
    u = User.query.filter_by(email='gno@test.bg').one()
    assert u.email_verified is False
    db.session.delete(u); db.session.commit()
