"""USA: the Rules of the Road exam is the same for every grade, so a US test has no tonnage (services/administration.py NO_TONNAGE_ADMINISTRATIONS):
upload without a tonnage, one test per level, no tonnage step in the library / demo; Bulgaria keeps its tonnage choice."""
from pathlib import Path
from app.models.test import Test
from tests.integration.test_option_images import _login_admin
from tests.integration.test_tonnage import _upload, _cleanup
from tests.integration.test_library_flags import _mk, _demo, US_IP, BG_IP

ROOT = Path(__file__).resolve().parents[2] / 'app'


def test_us_upload_needs_no_tonnage_and_creates_one_test_per_level(db, admin_user, app):
    c = _login_admin(app, admin_user)
    r = _upload(c, 'UsNoTon', administration='US', level='Operational + Management Level', exam_codes='["ONC01"]')
    assert r.status_code == 200
    rows = Test.query.filter_by(title='UsNoTon').all()
    assert len(rows) == 2 and {t.tonnage for t in rows} == {None} and {t.administration for t in rows} == {'US'}
    _cleanup(db, 'UsNoTon')


def test_bulgarian_upload_still_requires_the_tonnage(db, admin_user, app):
    c = _login_admin(app, admin_user)
    assert _upload(c, 'BgNeedsTon', administration='BG').status_code == 400
    assert Test.query.filter_by(title='BgNeedsTon').count() == 0


def test_us_test_edit_ignores_a_tonnage(db, admin_user, app):
    c = _login_admin(app, admin_user)
    _upload(c, 'UsEdit', administration='US', exam_codes='["ONC01"]')
    t = Test.query.filter_by(title='UsEdit').one()
    r = c.post(f'/admin/tests/{t.id}/update-info', json={'title': 'UsEdit', 'level': t.level, 'tonnage': 'both'})
    assert r.status_code == 200 and Test.query.filter_by(title='UsEdit').count() == 1
    assert 'id="testTonnage"' not in c.get(f'/admin/tests/{t.id}/edit').get_data(as_text=True)
    _cleanup(db, 'UsEdit')


def test_upload_popup_hides_the_tonnage_for_us():
    html = (ROOT / 'templates/admin/tests.html').read_text()
    js = (ROOT / 'static/js/admin_tests.js').read_text()
    assert 'id="uploadTonnageWrap"' in html and 'data-no-tonnage' in html
    assert 'function uploadUsesTonnage' in js and 'syncUploadTonnage' in js


def test_us_flag_has_no_tonnage_step_but_bg_keeps_it(db, client):
    Test.query.delete()
    db.session.commit()
    t = _mk(db, 'American test', 'US')
    t.tonnage = None
    _mk(db, 'Bulgarian test', 'BG')
    db.session.commit()
    us = _demo(client, US_IP)
    assert 'id="libFlow"' in us and 'data-no-tonnage="1"' in us
    client.delete_cookie('lib_admin')
    bg = _demo(client, BG_IP)
    assert 'data-no-tonnage' not in bg and 'id="tonnageStep"' in bg


def test_flow_js_skips_the_tonnage_step_for_a_country_without_tonnage():
    js = (ROOT / 'static/js/library-tonnage.js').read_text()
    assert 'function libNoTonnage' in js and 'libNoTonnage() || t.tonnage === libTonnage' in js
    assert "libStepOpen('deptSelect', true); libReveal('deptSelect')" in js and 'function libShowMaritime' in js


def test_us_flag_uses_the_us_positions_in_library_and_demo(db, client):
    Test.query.delete()
    db.session.commit()
    _mk(db, 'American test', 'US')
    _mk(db, 'Bulgarian test', 'BG')
    us = _demo(client, US_IP)
    assert 'data-admin="US"' in us and 'js/library-ranks.js' in us
    client.delete_cookie('lib_admin')
    assert 'data-admin="BG"' in _demo(client, BG_IP)
    js = (ROOT / 'static/js/library-ranks.js').read_text()
    for name in ('Master', 'Chief Mate', 'Second Mate', 'Third Mate', 'Chief Engineer', 'First Assistant Engineer',
                 'Second Assistant Engineer', 'Third Assistant Engineer', 'Able Seafarer', 'QMED'):
        assert name in js
    assert 'Cadet' not in js and 'Fourth' not in js                       # Bulgarian-only grades are not shown for the US flag
    for page in ('library.js', 'demo.js'):
        assert 'libRanks(' in (ROOT / 'static/js' / page).read_text()


def test_admin_tests_page_has_a_flag_per_administration_and_filters_the_cards(db, admin_user, app):
    Test.query.delete()
    db.session.commit()
    _mk(db, 'American test', 'US')
    _mk(db, 'Bulgarian test', 'BG')
    c = _login_admin(app, admin_user)
    bg = c.get('/admin/tests').get_data(as_text=True)                       # default: the first administration (BG)
    assert 'id="libFlags"' in bg and 'data-cookie="admin_tests_admin"' in bg and 'data-codes="BG,US"' in bg
    assert 'Bulgarian test' in bg and 'American test' not in bg
    c.set_cookie('admin_tests_admin', 'US')
    us = c.get('/admin/tests').get_data(as_text=True)
    assert 'American test' in us and 'Bulgarian test' not in us
    assert '<option value="US" selected' in us                              # the upload popup starts with the chosen flag
    c.set_cookie('admin_tests_admin', 'XX')                                 # an unknown value falls back to the first one
    assert 'Bulgarian test' in c.get('/admin/tests').get_data(as_text=True)
