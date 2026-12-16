"""Флаг-каросел в демото и библиотеката: избира администрацията (държавата), чиито тестове се показват (services/library_admin.py)."""
import json

import pytest

BG_IP, US_IP = '93.123.0.5', '8.8.8.8'


def _mk(db, title, administration):
    from app.models.test import Test
    qs = [{'id': 1, 'question': 'Q?', 'options': [{'letter': c, 'text': c, 'isCorrect': c == 'a'} for c in 'abcd']}]
    t = Test(title=title, category='deck', level='Operational Level', tonnage='over_500', administration=administration,
             questions_json=json.dumps(qs), question_count=1, is_demo=True)
    db.session.add(t)
    db.session.commit()
    return t


@pytest.fixture
def both(db):
    from app.models.test import Test
    Test.query.delete()
    db.session.commit()
    return _mk(db, 'Bulgarian test', 'BG'), _mk(db, 'American test', 'US')


def _demo(client, ip=None, cookie=None):
    if cookie:
        client.set_cookie('lib_admin', cookie)
    return client.get('/demo', headers={'X-Forwarded-For': ip or '127.0.0.1'}).get_data(as_text=True)


def _titles(html):
    return ('Bulgarian test' in html, 'American test' in html)


def test_ip_country_picks_the_flag_and_its_tests(both, client):
    assert _titles(_demo(client, BG_IP)) == (True, False)
    client.delete_cookie('lib_admin')
    assert _titles(_demo(client, US_IP)) == (False, True)


def test_the_visitors_flag_choice_wins_over_the_ip(both, client):
    html = _demo(client, BG_IP, cookie='US')
    assert _titles(html) == (False, True)
    assert 'class="lib-flag is-active" data-code="US"' in html


def test_unknown_ip_and_bad_cookie_fall_back_to_the_first_administration(both, client):
    assert _titles(_demo(client, None, cookie='XX')) == (True, False)


def test_carousel_has_both_flags_no_text_labels_and_is_hidden_with_one_administration(db, both, client):
    html = _demo(client, BG_IP)
    assert 'id="libFlags"' in html and html.count('class="lib-flag') >= 2
    assert 'data-codes="BG,US"' in html and 'js/library-flags.js' in html
    from app.models.test import Test
    Test.query.filter_by(administration='US').delete()
    db.session.commit()
    html = _demo(client, US_IP)
    assert 'id="libFlags"' not in html and _titles(html) == (True, False)     # only one administration has tests: nothing to choose


def test_badge_shows_only_the_chosen_administration(both, client):
    html = _demo(client, US_IP)
    assert 'role="note">US</span>' in html and 'BG · US' not in html


def test_library_page_follows_the_flag_too(both, client, basic_user):
    with client.session_transaction() as s:
        s['user_id'] = basic_user.id
    client.set_cookie('lib_admin', 'US')
    html = client.get('/library').get_data(as_text=True)
    assert 'American test' in html and 'Bulgarian test' not in html and 'id="libFlags"' in html


def test_flag_js_and_css_exist():
    from pathlib import Path
    root = Path(__file__).resolve().parents[2] / 'app' / 'static'
    js = (root / 'js' / 'library-flags.js').read_text()
    assert 'function libPickAdmin' in js and 'function libStepAdmin' in js and 'touchend' in js
    assert '.lib-flag.is-active' in (root / 'css' / 'dept-country.css').read_text()
