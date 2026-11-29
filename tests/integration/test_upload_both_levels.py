"""Качване с комбинирана опция „Operational + Management Level“: един файл -> два теста (по един за ниво), със снимките им."""
from app.models.test import Test, TestImage
from app.models.result import TestResult
from app.services.test_levels import expand_levels, BOTH_OPERATIONAL_MANAGEMENT
from tests.integration.test_option_images import _xlsx, _login_admin


def _upload(c, title, level, **extra):
    r = c.post('/admin/tests/upload', data={'file': (_xlsx(), 'x.xlsx'), 'title': title, 'category': 'deck',
                                            'level': level, **extra}, content_type='multipart/form-data')
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()


def _cleanup(db, title):
    for t in Test.query.filter_by(title=title).all():
        TestResult.query.filter_by(test_id=t.id).delete()
        TestImage.query.filter_by(test_id=t.id).delete()
        db.session.delete(t)
    db.session.commit()


def test_expand_levels():
    assert expand_levels(BOTH_OPERATIONAL_MANAGEMENT) == ['Operational Level', 'Management Level']
    assert expand_levels('Rating Level') == ['Rating Level']
    assert expand_levels('ETO') == ['ETO']


def test_combined_upload_creates_two_tests_with_images(db, admin_user, app):
    c = _login_admin(app, admin_user)
    try:
        d = _upload(c, 'BothLvl', BOTH_OPERATIONAL_MANAGEMENT)
        assert d['success'] and d['tests_created'] == 2
        tests = Test.query.filter_by(title='BothLvl').all()
        assert sorted(t.level for t in tests) == ['Management Level', 'Operational Level']
        assert tests[0].questions_json == tests[1].questions_json
        for t in tests:
            assert TestImage.query.filter_by(test_id=t.id).count() == 5      # 1 въпрос + 4 отговора
        assert d['images_saved'] == 10 == d['images_expected']
    finally:
        _cleanup(db, 'BothLvl')


def test_single_level_unchanged(db, admin_user, app):
    c = _login_admin(app, admin_user)
    try:
        d = _upload(c, 'OneLvl', 'Management Level')
        assert d['tests_created'] == 1 and d['images_saved'] == 5
        assert [t.level for t in Test.query.filter_by(title='OneLvl')] == ['Management Level']
    finally:
        _cleanup(db, 'OneLvl')


def test_combined_duplicate_flow_then_force(db, admin_user, app):
    c = _login_admin(app, admin_user)
    try:
        _upload(c, 'DupBoth', BOTH_OPERATIONAL_MANAGEMENT)
        d = _upload(c, 'DupBoth', BOTH_OPERATIONAL_MANAGEMENT)
        assert d.get('duplicate') is True
        r = c.post('/admin/tests/force-upload', json={'title': 'DupBoth (1)'})
        j = r.get_json()
        assert r.status_code == 200 and j['success'] and j['tests_created'] == 2
        copies = Test.query.filter_by(title='DupBoth (1)').all()
        assert sorted(t.level for t in copies) == ['Management Level', 'Operational Level']
        for t in copies:
            assert TestImage.query.filter_by(test_id=t.id).count() == 5
    finally:
        _cleanup(db, 'DupBoth'); _cleanup(db, 'DupBoth (1)')
