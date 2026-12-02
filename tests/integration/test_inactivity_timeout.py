"""Accounts left idle for 30+ minutes must be locked, even with the page open (background polls don't count)."""
import pathlib
from datetime import datetime

import pytest

from app.services.session_activity import counts_as_activity

AJAX = {'X-Requested-With': 'XMLHttpRequest'}
ROOT = pathlib.Path(__file__).resolve().parents[2]


def _login(app, user):
    c = app.test_client()
    res = c.post('/login', data={'email': user.email, 'password': 'Test123'}, headers=AJAX)
    assert res.get_json()['success']
    return c


def _now():
    return datetime.utcnow().timestamp()   # same clock as the server's inactivity check


def _set_last(c, ago_seconds):
    with c.session_transaction() as s:
        s['last_activity'] = _now() - ago_seconds
        return s['last_activity']


def _last(c):
    with c.session_transaction() as s:
        return s.get('last_activity')


@pytest.mark.parametrize('path', ['/notifications/unread', '/support/unread', '/api/my-usage',
                                  '/session-check', '/ping'])
def test_background_polls_do_not_renew_timer(app, basic_user, path):
    c = _login(app, basic_user)
    old = _set_last(c, 600)
    c.get(path, headers=AJAX)
    assert _last(c) == old


def test_ping_with_active_flag_renews_timer(app, basic_user):
    c = _login(app, basic_user)
    old = _set_last(c, 600)
    assert c.get('/ping?active=1').status_code == 200
    assert _last(c) > old


def test_real_request_renews_timer(app, basic_user):
    c = _login(app, basic_user)
    old = _set_last(c, 600)
    c.get('/dashboard')
    assert _last(c) > old


@pytest.mark.parametrize('path', ['/notifications/unread', '/support/unread', '/ping', '/session-check', '/api/my-usage'])
def test_expired_session_is_refused_by_background_polls(app, basic_user, path):
    c = _login(app, basic_user)
    _set_last(c, 31 * 60)
    res = c.get(path, headers=AJAX)
    assert res.status_code == 401
    assert res.get_json()['error'] == 'session_expired'
    with c.session_transaction() as s:
        assert 'user_id' not in s


def test_expired_page_request_redirects_to_login(app, basic_user):
    c = _login(app, basic_user)
    _set_last(c, 31 * 60)
    res = c.get('/dashboard')
    assert res.status_code == 302
    with c.session_transaction() as s:
        assert 'user_id' not in s


def test_not_expired_session_stays(app, basic_user):
    c = _login(app, basic_user)
    _set_last(c, 29 * 60)
    assert c.get('/session-check', headers=AJAX).status_code == 200


def test_counts_as_activity_rules():
    assert not counts_as_activity('/ping', {})
    assert counts_as_activity('/ping', {'active': '1'})
    assert not counts_as_activity('/notifications/unread', {})
    assert counts_as_activity('/dashboard', {})


def test_every_polled_url_is_listed():
    """Every URL that a script polls on a timer must be in BACKGROUND_PATHS."""
    from app.services.session_activity import BACKGROUND_PATHS
    for path in ('/notifications/unread', '/support/unread', '/admin/support/unread', '/api/my-usage'):
        assert path in BACKGROUND_PATHS
    js = (ROOT / 'app/static/js/base.js').read_text()
    assert "/ping?active=1" in js and "session_expired" in js
