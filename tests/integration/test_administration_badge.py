"""Administration of a test (BG ...): chosen at upload, stored per test, copied to level copies, shown as a static badge on the Maritime card."""
from pathlib import Path
from app.models.test import Test
from app.services.administration import ADMINISTRATIONS, used_codes
from tests.integration.test_option_images import _xlsx, _login_admin
from tests.integration.test_tonnage import _upload, _cleanup

ROOT = Path(__file__).resolve().parents[2]


def _post(c, title, **extra):
    data = {'file': (_xlsx(), 'x.xlsx'), 'title': title, 'category': 'deck', 'level': 'Operational Level', 'tonnage': 'over_500', **extra}
    return c.post('/admin/tests/upload', data=data, content_type='multipart/form-data')


def test_upload_requires_a_valid_administration(db, admin_user, app):
    c = _login_admin(app, admin_user)
    assert _post(c, 'AdmA').status_code == 400                           # nothing chosen: no hidden default
    assert _post(c, 'AdmA', administration='XX').status_code == 400
    assert Test.query.filter_by(title='AdmA').count() == 0


def test_upload_stores_the_administration_and_copies_keep_it(db, admin_user, app):
    c = _login_admin(app, admin_user)
    assert _upload(c, 'AdmB', tonnage='over_500', administration='BG').status_code == 200
    t = Test.query.filter_by(title='AdmB').one()
    assert t.administration == 'BG'
    c.post(f'/admin/tests/{t.id}/update-info', json={'title': 'AdmB', 'level': t.level, 'tonnage': 'both'})
    assert {x.administration for x in Test.query.filter_by(title='AdmB').all()} == {'BG'}
    assert 'BG' in used_codes()
    _cleanup(db, 'AdmB')


def test_badge_replaces_the_flag_on_the_maritime_card(db, admin_user, app, client):
    c = _login_admin(app, admin_user)
    _upload(c, 'AdmC', tonnage='over_500', administration='BG')
    html = client.get('/demo').get_data(as_text=True)
    card = html.split('id="maritimeStep"')[1].split('id="tonnageStep"')[0]
    assert '<span class="dept-badge"' in card and '>BG<' in card
    assert 'dept-flag' not in html
    _cleanup(db, 'AdmC')


def test_badge_css_is_static_and_not_clickable():
    css = (ROOT / 'app/static/css/dept-country.css').read_text()
    assert '@keyframes' not in css and 'animation:' not in css and 'pointer-events: none' in css and '#439EB2' in css
    assert 'BG' in ADMINISTRATIONS


def test_upload_popup_has_the_administration_field():
    html = (ROOT / 'app/templates/admin/tests.html').read_text()
    js = (ROOT / 'app/static/js/admin_tests.js').read_text()
    assert 'id="uploadAdministration"' in html
    assert "fd.append('administration'" in js
