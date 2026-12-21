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


def test_admin_upload_assigns_the_exams_from_the_q_code_of_the_title(db):
    import json
    from app.models.test import Test
    from app.routes.admin_tests_mgmt import create_tests_for_levels
    qs = [{'id': 1, 'question': 'Q?', 'options': [{'letter': c, 'text': c, 'isCorrect': c == 'a'} for c in 'abcd']}]
    created = create_tests_for_levels('Q460 Auxiliary Sail', 'deck', 'Operational Level', qs, [], None, 'US')
    bg = create_tests_for_levels('Q460 Bulgarian copy', 'deck', 'Operational Level', qs, [], 'over_500', 'BG')
    ids = [c['id'] for c in created + bg]
    try:
        assert json.loads(Test.query.get(created[0]['id']).exam_codes) == ['AXS01']
        assert Test.query.get(bg[0]['id']).exam_codes is None            # only the US deck tests carry exams
    finally:
        Test.query.filter(Test.id.in_(ids)).delete(synchronize_session=False)
        db.session.commit()


def test_js_shows_a_test_under_every_position_it_belongs_to():
    ranks = (ROOT / 'static/js/library-ranks.js').read_text()
    assert "kind === 'deck' && libArea" in ranks and 'code: p.code' in ranks
    tonnage = (ROOT / 'static/js/library-tonnage.js').read_text()
    assert 'codes.indexOf(r.code) < 0' in tonnage and 'seen[t.title]' in tonnage
    lib = (ROOT / 'static/js/library.js').read_text()
    assert 'libTestsForRank(cat, r)' in lib and "(r.code ? r.code+' · ' : '')" in lib
    assert 'libTestsForRank(category, {code: rankCodeMap[rankId]}, demoTests)' in (ROOT / 'static/js/demo.js').read_text()
