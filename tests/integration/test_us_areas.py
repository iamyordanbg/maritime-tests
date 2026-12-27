"""USA Deck department: the Deck card first opens six navigation areas (Oceans or Near Coastal, Great Lakes and Inland, River, Additional,
Towing Vessel, MODU), the chosen area then opens the positions. Engine and Bulgaria are unchanged (services/administration.py AREA_ADMINISTRATIONS)."""
from pathlib import Path

import pytest

from app.models.test import Test
from app.services.administration import has_areas
from tests.integration.test_library_flags import _mk, _demo, US_IP, BG_IP

ROOT = Path(__file__).resolve().parents[2] / 'app'
KEYS = ('oceans_near_coastal', 'great_lakes_inland', 'river', 'additional', 'towing_vessel', 'modu')


@pytest.fixture
def both(db):
    us = _mk(db, 'American areas test', 'US')
    us.tonnage = None
    bg = _mk(db, 'Bulgarian areas test', 'BG')
    db.session.commit()
    yield
    Test.query.filter(Test.id.in_([us.id, bg.id])).delete(synchronize_session=False)    # only its own rows: other tests share the database
    db.session.commit()


def test_only_the_us_flag_has_areas():
    assert has_areas('US') and not has_areas('BG') and not has_areas(None)


def test_us_page_has_the_six_area_buttons_and_bulgaria_none(both, client):
    us = _demo(client, US_IP)
    assert 'data-areas="1"' in us and 'id="areaStep"' in us
    assert 'class="lib-area-heading"' in us
    for key in KEYS:
        assert f'[["libPickArea","{key}"]]' in us
    assert us.count('area_') == 0 and us.count('<svg') >= 6
    for label in ('Oceans or Near Coastal', 'Great Lakes and Inland', 'River', 'Additional', 'Towing Vessel', 'MODU'):
        assert f'>{label}<' in us
    assert '[["libChooseDept","showDemoDept","deck"]]' in us and '[["libChooseDept","showDemoDept","engine"]]' in us
    client.delete_cookie('lib_admin')
    bg = _demo(client, BG_IP)
    assert 'data-areas' not in bg and 'id="tonnageStep"' in bg


def test_area_flow_js_opens_areas_only_for_deck_and_goes_back_step_by_step():
    js = (ROOT / 'static/js/library-tonnage.js').read_text()
    assert "dept === 'deck' && libHasAreas()" in js and 'function libPickArea' in js
    assert "getElementById('areaStep').classList.contains('lib-step-open')" in js
    assert 'libTestsForRank' in js and 'LIB_AREA_LABELS[libArea]' in js
    for key in KEYS:
        assert key in js


def test_no_inline_logic_in_the_area_step():
    html = (ROOT / 'templates/layouts/_tonnage_flow.html').read_text()
    assert 'onclick=' not in html and '<style' not in html


def test_us_page_carries_the_positions_of_every_area_and_bulgaria_does_not(both, client):
    import html as _html
    import json
    us = _demo(client, US_IP)
    raw = us.split('data-us-deck="', 1)[1].split('"', 1)[0]
    data = json.loads(_html.unescape(raw))
    assert set(data) == set(KEYS) and data['oceans_near_coastal'][0]['code'] == 'ONC01'
    client.delete_cookie('lib_admin')
    assert 'data-us-deck' not in _demo(client, BG_IP)


def test_demo_gives_the_exams_of_a_test_to_the_page(db, client):
    from app.models.test import Test
    t = _mk(db, 'Q100 Rules of the Road', 'US')
    t.exam_codes = '["ONC01", "GLI01"]'
    db.session.commit()
    try:
        assert '"exam_codes": ["ONC01", "GLI01"]' in _demo(client, US_IP)
    finally:
        Test.query.filter_by(id=t.id).delete()
        db.session.commit()


def test_demo_gives_the_exams_of_a_test_to_the_page_only_when_set(db, client):
    from app.models.test import Test
    t = _mk(db, 'Q100 Rules of the Road', 'US')
    db.session.commit()
    try:
        assert '"exam_codes": []' in _demo(client, US_IP)
    finally:
        Test.query.filter_by(id=t.id).delete()
        db.session.commit()


def test_js_shows_a_test_under_every_position_it_belongs_to():
    ranks = (ROOT / 'static/js/library-ranks.js').read_text()
    assert "kind === 'deck' && libArea" in ranks and 'code: p.code' in ranks
    tonnage = (ROOT / 'static/js/library-tonnage.js').read_text()
    assert 'codes.indexOf(r.code) < 0' in tonnage and 'seen[t.title]' in tonnage
    lib = (ROOT / 'static/js/library.js').read_text()
    assert 'libTestsForRank(cat, r)' in lib and "(r.code ? r.code+' · ' : '')" in lib
    assert 'libTestsForRank(category, {code: rankCodeMap[rankId]}, demoTests)' in (ROOT / 'static/js/demo.js').read_text()


# ---- the admin places a US Deck test under USCG exams (upload popup + edit page) ----
from tests.integration.test_option_images import _login_admin       # noqa: E402
from tests.integration.test_tonnage import _upload, _cleanup        # noqa: E402


def test_us_deck_upload_needs_at_least_one_exam(db, admin_user, app):
    c = _login_admin(app, admin_user)
    assert _upload(c, 'UsNoExam', administration='US').status_code == 400
    assert _upload(c, 'UsNoExam', administration='US', exam_codes='[]').status_code == 400
    assert _upload(c, 'UsNoExam', administration='US', exam_codes='["ONC99"]').status_code == 400
    assert _upload(c, 'UsNoExam', administration='US', exam_codes='nonsense').status_code == 400
    assert Test.query.filter_by(title='UsNoExam').count() == 0


def test_us_deck_upload_stores_the_chosen_exams_once_for_every_level(db, admin_user, app):
    import json
    c = _login_admin(app, admin_user)
    r = _upload(c, 'UsExams', administration='US', level='Operational + Management Level', exam_codes='["GLI01", "ONC03", "ONC01"]')
    assert r.status_code == 200
    rows = Test.query.filter_by(title='UsExams').all()
    assert len(rows) == 2 and {json.loads(t.exam_codes)[0] for t in rows} == {'ONC01'}
    assert all(json.loads(t.exam_codes) == ['ONC01', 'ONC03', 'GLI01'] for t in rows)
    _cleanup(db, 'UsExams')


def test_only_a_us_deck_test_has_exams(db, admin_user, app):
    c = _login_admin(app, admin_user)
    assert _upload(c, 'BgNoExam', administration='BG', tonnage='over_500', exam_codes='["ONC01"]').status_code == 200
    assert Test.query.filter_by(title='BgNoExam').one().exam_codes is None
    _cleanup(db, 'BgNoExam')


def test_edit_page_shows_and_saves_the_exams_of_a_us_deck_test(db, admin_user, app):
    import json
    c = _login_admin(app, admin_user)
    _upload(c, 'UsEditExam', administration='US', level='Operational + Management Level', exam_codes='["ONC01"]')
    t = Test.query.filter_by(title='UsEditExam').first()
    page = c.get(f'/admin/tests/{t.id}/edit').get_data(as_text=True)
    assert 'id="testExams"' in page and page.count('class="ex-code"') == 33
    assert 'value="ONC01" data-area="oceans_near_coastal" checked' in page and 'value="GLI01" data-area="great_lakes_inland" checked' not in page
    r = c.post(f'/admin/tests/{t.id}/update-info', json={'title': 'UsEditExam', 'level': t.level, 'exam_codes': ['TV02', 'GLI05']})
    assert r.status_code == 200
    assert all(json.loads(x.exam_codes) == ['GLI05', 'TV02'] for x in Test.query.filter_by(title='UsEditExam').all())      # both level copies
    assert c.post(f'/admin/tests/{t.id}/update-info', json={'title': 'UsEditExam', 'level': t.level, 'exam_codes': []}).status_code == 400
    assert c.post(f'/admin/tests/{t.id}/update-info', json={'title': 'UsEditExam', 'level': t.level, 'exam_codes': ['XX']}).status_code == 400
    _cleanup(db, 'UsEditExam')


def test_bulgarian_and_engine_edit_pages_have_no_exam_picker(db, admin_user, app):
    c = _login_admin(app, admin_user)
    _upload(c, 'BgEdit', administration='BG', tonnage='over_500')
    t = Test.query.filter_by(title='BgEdit').one()
    assert 'id="testExams"' not in c.get(f'/admin/tests/{t.id}/edit').get_data(as_text=True)
    _cleanup(db, 'BgEdit')


def test_upload_popup_has_the_exam_picker_only_js_for_us_deck():
    html = (ROOT / 'templates/admin/tests.html').read_text()
    js = (ROOT / 'static/js/admin_tests.js').read_text()
    assert 'id="uploadExamsWrap"' in html and "exam_picker('uploadExams'" in html
    assert "=== 'US' && uploadCategory === 'deck'" in js and "fd.append('exam_codes'" in js
    assert 'onclick=' not in (ROOT / 'templates/layouts/_exam_codes.html').read_text()


def test_edit_save_sends_the_exams_only_when_ticked_or_already_placed():
    js = (ROOT / 'static/js/admin_edit_test.js').read_text()
    assert 'function examsToSave' in js and 'codes.length || window.TEST_DATA.hasExams' in js
    html = (ROOT / 'templates/admin/edit_test.html').read_text()
    assert 'hasExams:' in html and 'ex-wide' not in html and 'exam_picker(\'testExams\'' in html


def test_flags_fold_with_the_steps():
    """Maritime leaves only the chosen flag, an open department folds the whole flag row away (JS + CSS wiring)."""
    import os
    root = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'static')
    read = lambda p: open(os.path.join(root, p), encoding='utf-8').read()
    tonnage, css = read('js/library-tonnage.js'), read('css/dept-country.css')
    assert "libFlagsMode('solo')" in tonnage and "libFlagsMode('all')" in tonnage and "libFlagsMode('gone')" in tonnage
    assert 'libEnterDept()' in read('js/library.js') and 'libEnterDept()' in read('js/demo.js')
    assert '.lib-flags.is-solo' in css and '.lib-flags.is-gone' in css
    assert "is-solo" in read('js/library-flags.js')


def test_areas_fold_flags_and_demo_title():
    import os
    root = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'static')
    tonnage = open(os.path.join(root, 'js', 'library-tonnage.js'), encoding='utf-8').read()
    css = open(os.path.join(root, 'css', 'dept-country.css'), encoding='utf-8').read()
    assert ".demo-hero" in tonnage and ".demo-hero.is-gone" in css
    assert "libFlagsMode('gone');                             // and the flags" in tonnage


def test_area_cards_fit_the_screen_on_pc():
    import os
    css = open(os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'static', 'css', 'library-tonnage.css'), encoding='utf-8').read()
    assert '@media (min-width: 1024px)' in css and '--area-h: clamp(' in css and '225px)' in css


def test_tonnage_choice_folds_flags_too():
    import os
    js = open(os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'static', 'js', 'library-tonnage.js'), encoding='utf-8').read()
    sel = js[js.index('function selectTonnage'):]
    assert "libFlagsMode('gone')" in sel.split('// Search jumps')[0]
    assert 'function libFlowFlagsMode' in js
