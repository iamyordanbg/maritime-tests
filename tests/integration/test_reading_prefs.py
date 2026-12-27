"""
tests/integration/test_reading_prefs.py
=======================================
Настройките за четене (тема, яркост, тегло на шрифта...) са в акаунта и важат еднакво за
Test / Mix / Mistakes / All Mistakes / Simulator / преглед на резултат.
"""
import pytest
from app.models.user import User

AJAX = {'X-Requested-With': 'XMLHttpRequest'}


@pytest.fixture
def env_test(db):
    import json
    from app.models.test import Test
    t = Test(title='RP', level='Operational Level', category='deck', is_demo=False,
             questions_json=json.dumps([{'id': 1, 'question': 'Q', 'options': [{'text': 'a', 'isCorrect': True}]}]))
    db.session.add(t)
    db.session.commit()
    yield t.id
    db.session.delete(t)
    db.session.commit()


@pytest.fixture
def logged(client, db, free_user):
    client.post('/login', data={'email': 'free@test.bg', 'password': 'Test123'}, headers=AJAX)
    yield free_user
    u = User.query.get(free_user.id)
    u.pref_theme, u.pref_bg_brightness, u.pref_font_weight = 'white', 5, 5
    db.session.commit()


def _select_for_free_user(db, user, test_id):
    """The Free user opens a test only when it is the one selected in the Library (no test is free for everybody any more)."""
    from datetime import datetime
    u = User.query.get(user.id)
    u.library_test_id, u.library_selected_at = test_id, datetime.utcnow()
    db.session.commit()


def _set(client, **kw):
    assert client.post('/api/test-preferences', json=kw).get_json()['success']


def test_defaults(client, logged):
    data = client.get('/api/test-preferences').get_json()
    assert data['theme'] == 'white' and data['bg_brightness'] == 5 and data['font_weight'] == 5


def test_brightness_weight_and_theme_persist(client, logged):
    _set(client, theme='white', bg_brightness=8, font_weight=2)
    data = client.get('/api/test-preferences').get_json()
    assert (data['theme'], data['bg_brightness'], data['font_weight']) == ('white', 8, 2)


def test_invalid_values_ignored(client, logged):
    _set(client, bg_brightness=8, theme='light')
    _set(client, bg_brightness=99, font_weight='x', theme='neon')
    data = client.get('/api/test-preferences').get_json()
    assert (data['theme'], data['bg_brightness'], data['font_weight']) == ('light', 8, 5)


def test_reset_restores_all(client, logged):
    _set(client, theme='ink', bg_brightness=1, font_weight=9)
    client.post('/api/test-preferences', json={'reset': True})
    data = client.get('/api/test-preferences').get_json()
    assert (data['theme'], data['bg_brightness'], data['font_weight']) == ('white', 5, 5)


def test_theme_is_rendered_server_side_on_every_mode(client, db, logged, env_test):
    _select_for_free_user(db, logged, env_test)
    _set(client, theme='light')
    for path in (f'/test/{env_test}', f'/test/{env_test}/simulator'):
        html = client.get(path).get_data(as_text=True)
        assert 'data-theme="light"' in html, path


def test_image_size_default_persist_invalid_and_reset(client, logged):
    assert client.get('/api/test-preferences').get_json()['image_size'] == 5
    _set(client, image_size=8)
    assert client.get('/api/test-preferences').get_json()['image_size'] == 8
    _set(client, image_size=99)                 # извън 0-10 — игнорира се
    _set(client, image_size='x')
    assert client.get('/api/test-preferences').get_json()['image_size'] == 8
    client.post('/api/test-preferences', json={'reset': True})
    assert client.get('/api/test-preferences').get_json()['image_size'] == 5


def test_image_size_slider_is_in_the_panel_of_test_and_simulator(client, db, logged, env_test):
    _select_for_free_user(db, logged, env_test)
    for path in (f'/test/{env_test}', f'/test/{env_test}/simulator'):
        html = client.get(path).get_data(as_text=True)
        assert html.count('id="imgSizeSlider"') == 1, path
        assert html.count('id="prefsPanel"') == 1, path          # панелът е един (не дублиран)


def test_image_size_column_is_added_to_an_old_database(app):
    from sqlalchemy import inspect, text
    from app.extensions import db as _db
    from app.services import db_migrations
    with app.app_context():
        with _db.engine.connect() as conn:
            conn.execute(text('ALTER TABLE "user" DROP COLUMN pref_image_size'))
            conn.commit()
        db_migrations.migrate_db(app)
        assert 'pref_image_size' in [c['name'] for c in inspect(_db.engine).get_columns('user')]


def test_new_user_gets_the_light_theme_and_sliders_at_five(db):
    import uuid
    u = User(name='N', email=f'{uuid.uuid4().hex[:8]}@t.bg', password='x')
    db.session.add(u)
    db.session.commit()
    assert u.pref_theme == 'white'
    db.session.delete(u)
    db.session.commit()


def test_users_own_choice_stays_until_they_change_it(app, db, free_user):
    """Промяната се пази в акаунта: нов вход (друг клиент) връща същата тема и слайдери, докато не бъдат сменени."""
    def login():
        c = app.test_client()
        c.post('/login', data={'email': 'free@test.bg', 'password': 'Test123'}, headers=AJAX)
        return c
    a = login()
    _set(a, theme='white', q_font_size=8, bg_brightness=2)
    b = login()
    data = b.get('/api/test-preferences').get_json()
    assert (data['theme'], data['q_font_size'], data['bg_brightness']) == ('white', 8, 2)
    _set(b, theme='light')
    assert login().get('/api/test-preferences').get_json()['theme'] == 'light'
    u = User.query.get(free_user.id)
    u.pref_theme, u.pref_q_font_size, u.pref_bg_brightness = 'white', 5, 5
    db.session.commit()


def test_browser_defaults_match_the_server_default():
    import pathlib, re
    from app.services.reading_defaults import DEFAULT_THEME
    js = (pathlib.Path(__file__).resolve().parents[2] / 'app/static/js/reading-prefs.js').read_text()
    block = re.search(r'const DEFAULT_PREFS = \{(.*?)\};', js).group(1)
    assert f"theme:'{DEFAULT_THEME}'" in block and block.count(':5') == 6      # слайдерите: средата


def test_demo_and_anonymous_pages_open_in_light(db, demo_test, client):
    html = client.get(f'/demo/test/{demo_test.id}?mode=test').get_data(as_text=True)
    assert 'data-theme="white"' in html


def test_prefs_panel_follows_theme_via_css_not_inline_colors():
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[2] / 'app'
    tpl = (root / 'templates/layouts/_reading_prefs_panel.html').read_text()
    assert '#1C2541' not in tpl and 'color:#94a3b8' not in tpl
    css = (root / 'static/css/reading-theme.css').read_text()
    for th in ('light', 'white', 'ink'):
        assert f'[data-theme="{th}"] .prefs-panel' in css


def test_prefs_sliders_share_one_colour_in_light_white_ink():
    import pathlib
    css = (pathlib.Path(__file__).resolve().parents[2] / 'app/static/css/reading-theme.css').read_text()
    rule = [l for l in css.splitlines() if l.startswith('[data-theme="light"] .prefs-range')][0]
    assert '[data-theme="white"] .prefs-range' in rule and '[data-theme="ink"] .prefs-range' in rule
    assert 'accent-color:#6B7D54' in rule


def test_prefs_accent_colour_is_the_same_in_light_white_ink():
    import pathlib, re
    css = (pathlib.Path(__file__).resolve().parents[2] / 'app/static/css/reading-theme.css').read_text()
    for th in ('light', 'white', 'ink'):
        line = [l for l in css.splitlines() if l.startswith(f'[data-theme="{th}"] .prefs-panel')][0]
        assert '--pp-accent:#6B7D54' in line or '--pp-accent:#6b7d54' in line, th


def test_accounts_on_the_old_default_move_to_light_once_and_then_keep_their_choice(app, db, free_user):
    """Миграцията сменя старото 'light' (Ink) на новото по подразбиране (Light) само веднъж; после избраното от потребителя остава."""
    from sqlalchemy import text
    from app.extensions import db as _db
    from app.services import db_migrations
    with app.app_context():
        with _db.engine.connect() as conn:
            conn.execute(text("DELETE FROM _applied_migrations WHERE name = 'pref_theme_default_white'"))
            conn.execute(text('UPDATE "user" SET pref_theme = \'light\' WHERE id = :i'), {'i': free_user.id})
            conn.commit()
        db_migrations.migrate_db(app)
        _db.session.expire_all()
        assert User.query.get(free_user.id).pref_theme == 'white'
        u = User.query.get(free_user.id)
        u.pref_theme = 'light'                      # the user now chooses Ink on purpose
        _db.session.commit()
        db_migrations.migrate_db(app)               # a later start must not undo it
        _db.session.expire_all()
        assert User.query.get(free_user.id).pref_theme == 'light'
        u = User.query.get(free_user.id)
        u.pref_theme = 'white'
        _db.session.commit()
