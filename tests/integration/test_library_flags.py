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


def test_no_country_badge_on_the_maritime_card(both, client):
    html = _demo(client, US_IP)
    assert 'dept-badge' not in html and 'BG · US' not in html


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


def _basic_with_test(db, test):
    """Платен потребител, който вече е избрал `test`."""
    from datetime import datetime, timedelta
    from werkzeug.security import generate_password_hash
    from app.models.user import User
    from app.models.plan_grant import PlanGrant
    u = User(name='Chosen', email=f'chosen{test.id}@test.bg', password=generate_password_hash('Test123'), plan='basic', is_active=True,
             is_admin=False, email_verified=True)
    db.session.add(u)
    db.session.commit()
    db.session.add(PlanGrant(user_id=u.id, plan='basic', quota=5, tests_used=0, library_test_id=test.id,
                             activated_at=datetime.utcnow(), expires_at=datetime.utcnow() + timedelta(days=7)))
    db.session.commit()
    return u


def _library(client, user, cookie=None, ip=None):
    with client.session_transaction() as s:
        s['user_id'] = user.id
    if cookie:
        client.set_cookie('lib_admin', cookie)
    return client.get('/library', headers={'X-Forwarded-For': ip or '127.0.0.1'}).get_data(as_text=True)


def test_user_who_chose_a_bulgarian_test_sees_only_the_bulgarian_library_without_flags(db, both, client):
    html = _library(client, _basic_with_test(db, both[0]), cookie='US', ip=US_IP)      # even a US cookie / IP does not matter
    assert 'Bulgarian test' in html and 'American test' not in html
    assert 'id="libFlags"' not in html


def test_user_who_chose_an_american_test_sees_only_the_american_library(db, both, client):
    html = _library(client, _basic_with_test(db, both[1]), ip=BG_IP)
    assert 'American test' in html and 'Bulgarian test' not in html and 'id="libFlags"' not in html


def test_user_without_a_chosen_test_still_gets_the_flags(db, both, client):
    from werkzeug.security import generate_password_hash
    from app.models.user import User
    u = User(name='New', email='new@test.bg', password=generate_password_hash('Test123'), plan='free', is_active=False,
             is_admin=False, email_verified=True)
    db.session.add(u)
    db.session.commit()
    assert 'id="libFlags"' in _library(client, u)


def test_inactive_flag_is_paler_and_the_blue_dots_are_gone():
    from pathlib import Path
    root = Path(__file__).resolve().parents[2] / 'app'
    css = (root / 'static' / 'css' / 'dept-country.css').read_text()
    assert 'opacity: .2; filter: grayscale(.6)' in css and 'lib-flag-dot' not in css
    assert 'lib-flag-dot' not in (root / 'templates' / 'layouts' / '_library_flags.html').read_text()


def test_phones_scroll_the_next_choice_into_view_after_picking_an_icon():
    from pathlib import Path
    static = Path(__file__).resolve().parents[2] / 'app' / 'static'
    tonnage = (static / 'js' / 'library-tonnage.js').read_text()
    assert "max-width: 767px" in tonnage and "scrollIntoView({ behavior: 'smooth', block: 'start' })" in tonnage
    assert "libReveal('tonnageStep')" in tonnage and 'libRevealOff = true' in tonnage       # not while a search jumps to a test
    flags = (static / 'js' / 'library-flags.js').read_text()
    assert 'libFlagsReveal' in flags and "getElementById('libFlags')" in flags
    assert 'scroll-margin-top' in (static / 'css' / 'library-tonnage.css').read_text()


def test_maritime_card_has_no_abbreviation_and_american_card_has_no_subtitle(both, client):
    """The flag already says which country it is (no USCG line). The American card is "Maritime" only; the Bulgarian one
    carries the wording with the subtitle."""
    client.delete_cookie('lib_admin')
    html = _demo(client, US_IP)
    assert 'lib-dept-admin' not in html and 'USCG</div>' not in html
    assert 'Questions for seafarer exams' not in html and 'Въпроси за изпити на моряци' not in html
    assert 'class="lib-dept-title">Maritime<' in html or 'class="lib-dept-title">Морски<' in html
    client.delete_cookie('lib_admin')
    html = _demo(client, BG_IP)
    assert 'lib-dept-admin' not in html and 'USCG</div>' not in html
    assert 'Questions for seafarer exams' in html or 'Въпроси за изпити на моряци' in html
