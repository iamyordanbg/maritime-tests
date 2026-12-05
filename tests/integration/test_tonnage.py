"""Tonnage of a test: required at upload, editable, copied to level copies, passed to the library."""
import pytest
from app.models.test import Test, TestImage
from app.models.result import TestResult
from app.services.tonnage import TONNAGES
from tests.integration.test_option_images import _xlsx, _login_admin


def _upload(c, title, **extra):
    data = {'file': (_xlsx(), 'x.xlsx'), 'title': title, 'category': 'deck', 'level': 'Operational Level', 'administration': 'BG', **extra}
    return c.post('/admin/tests/upload', data=data, content_type='multipart/form-data')


def _cleanup(db, title):
    for t in Test.query.filter_by(title=title).all():
        TestResult.query.filter_by(test_id=t.id).delete()
        TestImage.query.filter_by(test_id=t.id).delete()
        db.session.delete(t)
    db.session.commit()


def test_upload_without_tonnage_is_refused(db, admin_user, app):
    c = _login_admin(app, admin_user)
    assert _upload(c, 'TonA').status_code == 400
    assert _upload(c, 'TonA', tonnage='huge').status_code == 400
    assert Test.query.filter_by(title='TonA').count() == 0


@pytest.mark.parametrize('key', list(TONNAGES))
def test_upload_stores_the_chosen_tonnage(db, admin_user, app, key):
    c = _login_admin(app, admin_user)
    assert _upload(c, 'TonB', tonnage=key).status_code == 200
    assert Test.query.filter_by(title='TonB').one().tonnage == key
    _cleanup(db, 'TonB')


def test_update_info_changes_and_validates_tonnage(db, admin_user, app):
    c = _login_admin(app, admin_user)
    _upload(c, 'TonC', tonnage='over_500')
    t = Test.query.filter_by(title='TonC').one()
    assert c.post(f'/admin/tests/{t.id}/update-info', json={'title': 'TonC', 'tonnage': 'x'}).status_code == 400
    r = c.post(f'/admin/tests/{t.id}/update-info', json={'title': 'TonC', 'level': t.level, 'tonnage': 'up_to_500'})
    assert r.status_code == 200
    assert Test.query.get(t.id).tonnage == 'up_to_500'
    _cleanup(db, 'TonC')


def test_combined_level_upload_gives_both_tests_the_tonnage(db, admin_user, app):
    c = _login_admin(app, admin_user)
    _upload(c, 'TonD', tonnage='up_to_500', level='Operational + Management Level')
    tests = Test.query.filter_by(title='TonD').all()
    assert len(tests) == 2 and {t.tonnage for t in tests} == {'up_to_500'}
    _cleanup(db, 'TonD')


def test_library_page_gets_tonnage_for_every_test(db, basic_user, client):
    t = Test.query.filter_by(title='Fixture Test').one()
    t.tonnage = 'over_500'
    db.session.commit()
    client.post('/login', data={'email': 'basic@test.bg', 'password': 'Test123'},
                headers={'X-Requested-With': 'XMLHttpRequest'})
    html = client.get('/library').get_data(as_text=True)
    assert '"tonnage": "over_500"' in html
    assert 'Large vessels' not in html and 'Fishing vessels and small craft' not in html
    assert html.count('class="lib-back-btn"') == 1 and 'libBack' in html   # one arrow for every step and department
    for need in ('showTonnages', 'selectTonnage', 'tonCard-over_500', 'tonCard-up_to_500', 'id="deptSelect"'):
        assert need in html


def test_rating_level_tests_go_to_the_ratings_section_of_their_department(db, basic_user, client):
    from app.services.dashboard_stats import library_level_key
    from app.routes.dashboard import LEVEL_MAP
    assert library_level_key('Rating Level', 'deck', LEVEL_MAP) == 'rating_deck'
    assert library_level_key('Rating Level', 'engine', LEVEL_MAP) == 'rating_engine'
    assert library_level_key('Management Level', 'deck', LEVEL_MAP) == 'management'
    t = Test.query.filter_by(title='Fixture Test').one()
    t.level = 'Rating Level'
    db.session.commit()
    client.post('/login', data={'email': 'basic@test.bg', 'password': 'Test123'},
                headers={'X-Requested-With': 'XMLHttpRequest'})
    html = client.get('/library').get_data(as_text=True)
    assert '"level_key": "rating_deck"' in html


def test_demo_page_starts_with_maritime_and_gets_tonnage_and_rating_section(db, demo_test, client):
    demo_test.tonnage = 'over_500'
    demo_test.level = 'Rating Level'
    db.session.commit()
    html = client.get('/demo').get_data(as_text=True)
    for need in ('id="libFlow"', 'showTonnages', 'selectTonnage', 'showDemoDept', 'libBack', 'tonCard-over_500'):
        assert need in html
    assert 'Large vessels' not in html and 'dept-back' not in html
    assert html.count('class="lib-back-btn"') == 1
    assert '"tonnage": "over_500"' in html and '"level_key": "support"' in html


def test_both_tonnages_upload_creates_one_test_per_tonnage_with_images(db, admin_user, app):
    c = _login_admin(app, admin_user)
    r = _upload(c, 'TonE', tonnage='both')
    assert r.status_code == 200 and r.get_json()['tests_created'] == 2
    tests = Test.query.filter_by(title='TonE').all()
    assert sorted(t.tonnage for t in tests) == ['over_500', 'up_to_500']
    assert len({t.questions_json for t in tests}) == 1 and len({t.question_count for t in tests}) == 1
    _cleanup(db, 'TonE')


def test_both_tonnages_and_both_levels_make_four_tests(db, admin_user, app):
    c = _login_admin(app, admin_user)
    _upload(c, 'TonF', tonnage='both', level='Operational + Management Level')
    got = {(t.level, t.tonnage) for t in Test.query.filter_by(title='TonF').all()}
    assert got == {(lv, tn) for lv in ('Operational Level', 'Management Level') for tn in TONNAGES}
    _cleanup(db, 'TonF')


def test_editor_both_tonnages_copies_test_once(db, admin_user, app):
    c = _login_admin(app, admin_user)
    _upload(c, 'TonG', tonnage='over_500')
    t = Test.query.filter_by(title='TonG').one()
    body = {'title': 'TonG', 'level': t.level, 'tonnage': 'both'}
    r = c.post(f'/admin/tests/{t.id}/update-info', json=body)
    assert r.status_code == 200 and len(r.get_json()['created_levels']) == 1
    assert sorted(x.tonnage for x in Test.query.filter_by(title='TonG').all()) == ['over_500', 'up_to_500']
    c.post(f'/admin/tests/{t.id}/update-info', json=body)                      # повторно запазване не прави трети тест
    assert Test.query.filter_by(title='TonG').count() == 2
    _cleanup(db, 'TonG')


def test_both_is_only_a_menu_choice_never_stored(db, admin_user, app):
    c = _login_admin(app, admin_user)
    _upload(c, 'TonH', tonnage='both')
    assert all(t.tonnage in TONNAGES for t in Test.query.filter_by(title='TonH').all())
    _cleanup(db, 'TonH')
