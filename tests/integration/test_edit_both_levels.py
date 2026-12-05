"""Редактор на тест: „Operational + Management Level“ -> тестът остава Operational, създава се копие за Management (въпроси + снимки)."""
from app.models.test import Test, TestImage
from app.models.result import TestResult
from app.services.test_levels import BOTH_OPERATIONAL_MANAGEMENT
from app.utils import r2_storage
from tests.integration.test_option_images import _xlsx, _login_admin


def _make(c, title):
    r = c.post('/admin/tests/upload', data={'file': (_xlsx(), 'x.xlsx'), 'title': title, 'category': 'deck',
                                            'level': 'Rating Level', 'tonnage': 'over_500', 'administration': 'BG'}, content_type='multipart/form-data')
    assert r.status_code == 200 and r.get_json()['success']
    return Test.query.filter_by(title=title).one()


def _cleanup(db, title):
    for t in Test.query.filter_by(title=title).all():
        TestResult.query.filter_by(test_id=t.id).delete()
        TestImage.query.filter_by(test_id=t.id).delete()
        db.session.delete(t)
    db.session.commit()


def _update(c, t, level, title=None):
    r = c.post(f'/admin/tests/{t.id}/update-info', json={'title': title or t.title, 'level': level})
    assert r.status_code == 200
    return r.get_json()


def test_combined_edit_creates_copy_with_images(db, admin_user, app):
    c = _login_admin(app, admin_user)
    try:
        t = _make(c, 'EditBoth'); tid = t.id
        j = _update(c, t, BOTH_OPERATIONAL_MANAGEMENT)
        assert j['success'] and j['level'] == 'Operational Level' and j['created_levels'] == ['Management Level']
        rows = {x.level: x for x in Test.query.filter_by(title='EditBoth').all()}
        assert set(rows) == {'Operational Level', 'Management Level'} and rows['Operational Level'].id == tid
        assert rows['Management Level'].questions_json == rows['Operational Level'].questions_json
        assert TestImage.query.filter_by(test_id=rows['Management Level'].id).count() == 5
        assert TestImage.query.filter_by(test_id=tid).count() == 5
        # втори запис не прави трето копие
        assert _update(c, rows['Operational Level'], BOTH_OPERATIONAL_MANAGEMENT)['created_levels'] == []
        assert Test.query.filter_by(title='EditBoth').count() == 2
    finally:
        _cleanup(db, 'EditBoth')


def test_single_level_edit_unchanged(db, admin_user, app):
    c = _login_admin(app, admin_user)
    try:
        t = _make(c, 'EditOne')
        j = _update(c, t, 'Management Level')
        assert j['level'] == 'Management Level' and j['created_levels'] == []
        assert Test.query.filter_by(title='EditOne').count() == 1
    finally:
        _cleanup(db, 'EditOne')


def test_copy_uses_r2_copy_when_images_in_r2(db, admin_user, app, monkeypatch):
    c = _login_admin(app, admin_user)
    monkeypatch.setattr(r2_storage, 'is_r2_configured', lambda: True)
    monkeypatch.setattr(r2_storage, '_get_client', lambda: None)
    monkeypatch.setattr(r2_storage, 'upload_image', lambda *a, **k: None)
    calls = []
    monkeypatch.setattr(r2_storage, 'copy_image', lambda s, d, q, f: calls.append((s, d, q)) or r2_storage._key_for(d, q, f))
    try:
        t = _make(c, 'EditR2')
        _update(c, t, BOTH_OPERATIONAL_MANAGEMENT)
        other = Test.query.filter_by(title='EditR2', level='Management Level').one()
        assert len(calls) == 5 and all(s == t.id and d == other.id for s, d, _ in calls)
        rows = TestImage.query.filter_by(test_id=other.id).all()
        assert len(rows) == 5 and all(r.storage == 'r2' and r.r2_key.startswith(f'tests/{other.id}/') for r in rows)
    finally:
        _cleanup(db, 'EditR2')
