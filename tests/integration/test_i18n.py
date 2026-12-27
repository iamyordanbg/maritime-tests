"""Interface language of the signed-in app (services/i18n.py, services/i18n_bg.py, templates/_app_lang.html)."""
import re
import glob
from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models.user import User
from app.services.i18n import translate
from app.services.i18n_bg import BG

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = (glob.glob(str(ROOT / 'app/templates/user/*.html')) + glob.glob(str(ROOT / 'app/templates/layouts/*.html'))
             + [str(ROOT / 'app/templates/billing/plans.html'), str(ROOT / 'app/templates/_app_lang.html'),
                str(ROOT / 'app/templates/demo.html')])
KEY = re.compile(r"\{\{\s*_\(\s*'((?:[^'\\]|\\.)*)'\s*\)\s*\}\}")
PAGES = ['/dashboard', '/library', '/history', '/all-mistakes']


@pytest.fixture
def user_client(app):
    with app.app_context():
        u = User(name="I18n User", email="i18n@test.bg", password=generate_password_hash("Test123"), plan="free",
                 is_active=True, email_verified=True)
        db.session.add(u); db.session.commit(); uid = u.id
    c = app.test_client()
    with c.session_transaction() as s:
        s['user_id'] = uid
    yield c
    with app.app_context():
        User.query.filter_by(id=uid).delete(synchronize_session=False); db.session.commit()


def test_every_template_text_has_a_bulgarian_entry():
    missing = []
    for f in TEMPLATES:
        for k in KEY.findall(Path(f).read_text()):
            k = k.replace("\\'", "'").replace('\\\\', '\\')
            if k not in BG:
                missing.append((Path(f).name, k))
    assert not missing, missing


def test_translate_uses_the_dictionary_and_keeps_unknown_texts():
    assert translate('Library', 'bg') == 'Библиотека'
    assert translate('Library', 'en') == 'Library'
    assert translate('A text nobody translated yet', 'bg') == 'A text nobody translated yet'


def test_set_language_saves_the_cookie_and_rejects_unknown_languages(client):
    r = client.post('/set-language', data={'lang': 'bg'})
    assert r.status_code == 200 and r.get_json()['lang'] == 'bg'
    assert 'landing_lang=bg' in r.headers.get('Set-Cookie', '')
    assert client.post('/set-language', data={'lang': 'de'}).status_code == 400


def test_pages_follow_the_language_cookie(user_client):
    for url in PAGES:
        en = user_client.get(url)
        assert en.status_code == 200, url
        assert '<html lang="en">' in en.get_data(as_text=True), url
    user_client.set_cookie('landing_lang', 'bg')
    for url in PAGES:
        r = user_client.get(url)
        html = r.get_data(as_text=True)
        assert r.status_code == 200, url
        assert '<html lang="bg">' in html and 'window.UI_LANG = "bg"' in html, url
        assert 'Библиотека' in html and 'История' in html, url      # the menu
        assert "{{ _(" not in html and '{{_(' not in html, url        # nothing left unrendered


def test_language_picker_is_only_in_settings_with_icon_and_initials(user_client):
    user_client.set_cookie('landing_lang', 'bg')
    dash = user_client.get('/dashboard').get_data(as_text=True)
    assert 'lang-pick--header' not in dash and 'lang-pick--side' not in dash and 'lang-pick--inline' not in dash 
    # one in General (phones) and one at the bottom of the settings list (computers); CSS shows only one of them
    assert dash.count('lang-pick--row') == 2 and dash.count('class="app-lang-ico"') == 2
    settings = dash.split('id="settingsModal"')[1].split('id="supportModal"')[0]
    assert settings.count('lang-pick--row') == 2 and 'class="sm-list-lang"' in settings
    head = dash.split('class="dash-header-actions"')[1].split('id="inboxBtn"')[0]
    assert 'app-lang' not in head                                     # no language picker in the header next to the envelope
    assert 'class="lang-code">BG<' in dash and 'class="lang-code">EN<' in dash
    assert 'lang-flag' not in dash.split('class="lang-pick app-lang')[1].split('</div>')[0]
    lib = user_client.get('/library').get_data(as_text=True)
    assert 'lang-pick--header' not in lib and 'lang-pick--side' not in lib and 'lang-pick--inline' not in lib
    css = (ROOT / 'app/static/css/lang-switch.css').read_text()
    assert 'lang-pick--header' not in css
    assert 'color:#94a3b8' in css
    assert 'outline:2px' not in css


def test_admin_stays_english_even_with_the_bulgarian_cookie(app):
    with app.app_context():
        a = User(name="Adm I18n", email="adm-i18n@test.bg", password=generate_password_hash("Test123"), plan="free",
                 is_active=False, email_verified=True, is_admin=True)
        db.session.add(a); db.session.commit(); uid = a.id
    c = app.test_client()
    with c.session_transaction() as s:
        s['user_id'] = uid; s['is_admin'] = True
    c.set_cookie('landing_lang', 'bg')
    html = c.get('/admin/users').get_data(as_text=True)
    assert '<html lang="en">' in html
    with app.app_context():
        User.query.filter_by(id=uid).delete(synchronize_session=False); db.session.commit()


def test_landing_popups_follow_the_landing_language_not_the_cookie(client):
    client.set_cookie('landing_lang', 'bg')
    en = client.get('/en').get_data(as_text=True)
    assert '<html lang="en">' in en and 'Sign in to your account' in en
    client.set_cookie('landing_lang', 'en')
    bg = client.get('/', follow_redirects=True)
    assert bg.request.path == '/en'          # English cookie: "/" opens the English landing (unchanged behaviour)
    client.delete_cookie('landing_lang')
    bg = client.get('/').get_data(as_text=True)
    assert '<html lang="bg">' in bg and 'Влез в акаунта си' in bg


def test_javascript_gets_the_dictionary_only_in_bulgarian(user_client):
    assert 'window.I18N = {}' in user_client.get('/library').get_data(as_text=True)
    user_client.set_cookie('landing_lang', 'bg')
    html = user_client.get('/library').get_data(as_text=True)
    assert 'window.I18N = {' in html and 'window.I18N = {}' not in html
    assert html.index('window.I18N') < html.index('js/i18n.js') < html.index('<body') < html.index('js/base.js')


def test_every_javascript_text_has_a_bulgarian_entry():
    from app.services.i18n_bg_js import BG_JS
    js_call = re.compile(r"(?<![\w$.])t\(\s*(['\"])((?:(?!\1)[^\\]|\\.)*)\1")
    missing = []
    for f in glob.glob(str(ROOT / 'app/static/js/*.js')):
        for _q, key in js_call.findall(Path(f).read_text()):
            key = key.replace("\\'", "'")
            if key not in BG_JS:
                missing.append((Path(f).name, key))
    assert not missing, missing


@pytest.mark.real_first_visit_lang
def test_first_visit_without_a_choice_is_bulgarian_and_the_choice_wins(user_client):
    """No IP detection: with no cookie the app opens in Bulgarian (all tests are by the Bulgarian administration);
    the visitor's own choice (cookie) always wins; the admin panel stays English."""
    from app.services.i18n import FIRST_VISIT_LANG
    assert FIRST_VISIT_LANG == 'bg'
    html = user_client.get('/dashboard').get_data(as_text=True)
    assert '<html lang="bg">' in html
    user_client.set_cookie('landing_lang', 'en')
    assert '<html lang="en">' in user_client.get('/dashboard').get_data(as_text=True)
    user_client.set_cookie('landing_lang', 'xx')                     # broken cookie -> the first-visit language
    assert '<html lang="bg">' in user_client.get('/dashboard').get_data(as_text=True)


def test_demo_page_follows_the_language_and_has_one_login_button_and_the_landing_menu(client):
    """Free demo: the interface texts follow the language cookie; the header has ONE Login button (in that language) for laptops/PCs
    and only the hamburger (the same menu as the landing page, with the language row) for phones/tablets."""
    client.set_cookie('landing_lang', 'bg')
    bg = client.get('/demo').get_data(as_text=True)
    assert '<html lang="bg">' in bg and 'Започни да решаваш' in bg and 'Разгледай примерни въпроси без регистрация' in bg
    assert 'placeholder="Търси тестове..."' in bg and 'Въпроси от Морска администрация за палубна команда' in bg
    assert 'Искаш достъп до всички тестове?' in bg
    assert "{{ _(" not in bg and 'window.I18N = {' in bg and 'window.I18N = {}' not in bg
    hdr = bg.split('<header class="demo-hdr">')[1].split('</header>')[0]
    assert hdr.count('openLoginModal') == 1 and 'demo-hdr-login">Вход</a>' in hdr and 'Sign Up' not in hdr   # ONE login button, in Bulgarian
    assert 'id="hamburgerBtn"' in hdr and 'lang-pick' not in hdr
    menu = bg.split('id="mobileMenu"')[1].split('</main>')[0]
    assert 'href="/#how"' in menu and 'href="/#plans"' in menu and 'href="/#faq"' in menu and 'href="/#contact"' in menu
    assert 'class="ll ll--menu"' in menu and 'href="/demo" hreflang="en"' in menu and '>Вход</button>' in menu     # language row stays on the demo
    assert 'js/mobile-menu.js' in bg and 'js/lang-switch.js' in bg and 'css/mobile-menu.css' in bg
    client.set_cookie('landing_lang', 'en')
    en = client.get('/demo').get_data(as_text=True)
    assert '<html lang="en">' in en and 'Start practicing' in en and 'Започни да решаваш' not in en
    hdr = en.split('<header class="demo-hdr">')[1].split('</header>')[0]
    assert 'demo-hdr-login">Login</a>' in hdr and 'href="/demo" hreflang="bg"' in en.split('id="mobileMenu"')[1]


def test_demo_javascript_texts_have_bulgarian_entries_and_buttons_do_not():
    from app.services.i18n_bg_js import BG_JS
    js = (ROOT / 'app/static/js/demo.js').read_text()
    keys = re.findall(r"(?<![\w$.])t\(\s*'((?:[^'\\]|\\.)*)'\s*\)", js)
    assert {'questions', 'Available tests', 'Tests coming soon', 'No tests found'} <= set(keys)
    assert all(k in BG_JS for k in keys), [k for k in keys if k not in BG_JS]
    assert "${t('Load')} <span" in js and "${t('All questions in order')}" in js      # the Load button and its menu follow the chosen language
    assert 'renderTestCard(tst)' in js                         # the parameter must not shadow the translation function t()


def test_menu_header_is_set_only_by_the_demo_page():
    users = [f.name for f in (ROOT / 'app/templates').rglob('*.html') if 'public_menu_header' in f.read_text() and f.name != '_public_header.html']
    assert users == ['demo.html']


def test_library_test_popup_is_in_one_language(user_client):
    """The "You selected ..." popup shows the devices note in the chosen language only (no English next to Bulgarian)."""
    from app.services.session_guard import DEVICE_POLICY_NOTICE
    user_client.set_cookie('landing_lang', 'bg')
    html = user_client.get('/library').get_data(as_text=True)
    assert DEVICE_POLICY_NOTICE not in html and 'Акаунтът ти може да се ползва на 2 устройства' in html
    user_client.set_cookie('landing_lang', 'en')
    assert DEVICE_POLICY_NOTICE in user_client.get('/library').get_data(as_text=True)


def test_select_test_errors_follow_the_language(user_client):
    user_client.set_cookie('landing_lang', 'bg')
    r = user_client.post('/library/select', json={'test_id': 'x', 'action': 'bad'})
    msg = r.get_json().get('message', '')
    assert r.status_code == 400 and not msg.startswith('Invalid')


def test_maritime_card_text_is_in_the_page_html_for_search_engines(client):
    """The Maritime card (title + subtitle) is plain HTML text on the demo page, in the page language, so it is indexed."""
    client.set_cookie('landing_lang', 'bg')
    bg = client.get('/demo').get_data(as_text=True)
    assert '<div class="lib-dept-title">Морски тестове</div>' in bg and '<div class="lib-dept-subtitle">Въпроси за изпити на моряци</div>' in bg
    client.set_cookie('landing_lang', 'en')
    en = client.get('/demo').get_data(as_text=True)
    assert '<div class="lib-dept-title">Maritime tests</div>' in en and '<div class="lib-dept-subtitle">Questions for seafarer exams</div>' in en


@pytest.mark.real_first_visit_lang
def test_demo_title_and_description_follow_the_language_and_search_engines_get_bulgarian(client):
    """/demo: <title>, description, og:/twitter: tags are in the page language; a search engine (no cookie, no country) gets Bulgarian."""
    client.set_cookie('landing_lang', 'bg')
    bg = client.get('/demo').get_data(as_text=True)
    assert '<title>Тестове от Морска администрация – демо | MARADTEST.COM</title>' in bg
    assert 'name="description" content="Тестове за правоспособност на море от Морска администрация за палуба и машина. Провери знанията си и се подготви. Започни да решаваш сега!"' in bg
    assert 'property="og:description" content="Тестове за правоспособност на море от Морска администрация' in bg and 'безплатно' not in bg.split('name="description"')[1].split('>')[0].lower()
    assert 'property="og:title" content="Тестове от Морска администрация' in bg and 'name="twitter:title" content="Тестове от Морска администрация' in bg
    assert 'Free Maritime Exam Demo Tests' not in bg
    client.set_cookie('landing_lang', 'en')
    en = client.get('/demo').get_data(as_text=True)
    assert '<title>Free Maritime Exam Demo Tests | MARADTEST.COM</title>' in en and 'content="Try free maritime exam tests without registering' in en
    client.delete_cookie('landing_lang')
    bot = client.get('/demo', headers={'User-Agent': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'}).get_data(as_text=True)
    assert '<title>Тестове от Морска администрация' in bot


@pytest.mark.real_first_visit_lang
def test_landing_description_is_bulgarian_on_the_main_page_and_different_from_the_demo(client):
    """/ : the description is the training one (not the demo's); /en keeps its English one; no "free" / payment wording."""
    bg = client.get('/').get_data(as_text=True)
    d = 'Тестове от Морска администрация за палубна и машинна команда. Тренирай навсякъде, намали грешките до минимум и се подготви уверено.'
    assert f'name="description" content="{d}"' in bg and f'property="og:description" content="{d}"' in bg and d in bg
    assert 'безплатн' not in d.lower()
    en = client.get('/en').get_data(as_text=True)
    assert 'Practice tests for Bulgarian Maritime Administration exams' in en and d not in en
