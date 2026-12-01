"""Редактор: бутон „Delete whole question“ — въпросът изчезва от теста (не остава празно място), със снимките му; броячите не показват разлика."""
import json

from app.models.result import TestResult
from app.models.test import Test, TestImage
from app.services.test_counters import card_counters
from app.utils.images import option_image_id
from tests.integration.test_edit_pictures import _cleanup, _fake_r2, _login_admin, _png, _upload, _make_test


def _delete(c, t, qid):
    return c.post(f'/admin/tests/{t.id}/questions/{qid}/delete')


def _counters(t):
    return card_counters([Test.query.get(t.id)])[t.id]


def test_delete_removes_question_images_and_keeps_counters_equal(db, admin_user, app, monkeypatch):
    fake = _fake_r2(monkeypatch)
    c = _login_admin(app, admin_user); t = _make_test(db, 'DelQ')
    try:
        _upload(c, t, 1, 'q'); _upload(c, t, 1, '2'); _upload(c, t, 2, 'q')
        t = Test.query.get(t.id); t.questions_at_upload = 2; t.images_at_upload = 3; db.session.commit()
        assert _counters(t)['images']['state'] == 'ok'
        r = _delete(c, t, 1)
        body = r.get_json()
        assert r.status_code == 200 and body['success'] and body['removed_images'] == 2 and body['question_count'] == 1
        t = Test.query.get(t.id)
        assert [q['id'] for q in t.get_questions()] == [2] and t.question_count == 1       # останалият въпрос пази id-то си
        assert sorted(x.question_id for x in TestImage.query.filter_by(test_id=t.id)) == [2]
        assert set(fake.objects) == {f'tests/{t.id}/questions/2.png'}                       # R2 е почистен
        c1 = _counters(t)
        assert (t.questions_at_upload, t.images_at_upload) == (1, 1)
        assert c1['questions']['state'] == 'ok' and c1['images']['state'] == 'ok'
        assert _delete(c, t, 1).status_code == 400                                          # вече го няма
    finally:
        _cleanup(db, 'DelQ')


def test_delete_keeps_unknown_counters_unknown_and_refuses_the_last_question(db, admin_user, app):
    c = _login_admin(app, admin_user); t = _make_test(db, 'DelQ2')
    try:
        assert _delete(c, t, 2).status_code == 200
        t = Test.query.get(t.id)
        assert t.questions_at_upload is None and t.images_at_upload is None
        r = _delete(c, t, 1)
        assert r.status_code == 400 and 'last question' in r.get_json()['error']
        assert len(Test.query.get(t.id).get_questions()) == 1
    finally:
        _cleanup(db, 'DelQ2')


def test_saving_the_editor_after_delete_does_not_bring_the_question_back(db, admin_user, app):
    c = _login_admin(app, admin_user); t = _make_test(db, 'DelQ3')
    try:
        _delete(c, t, 1)
        remaining = Test.query.get(t.id).get_questions()
        r = c.post(f'/admin/tests/{t.id}/questions', json={'questions': remaining})
        assert r.status_code == 200
        t = Test.query.get(t.id)
        assert [q['id'] for q in t.get_questions()] == [2] and t.question_count == 1
    finally:
        _cleanup(db, 'DelQ3')


def test_editor_page_has_the_delete_button_for_questions(db, admin_user, app):
    c = _login_admin(app, admin_user); t = _make_test(db, 'DelQ4')
    try:
        html = c.get(f'/admin/tests/{t.id}/edit').get_data(as_text=True)
        assert 'id="et-edit-delete"' in html and 'onclick=' not in html
    finally:
        _cleanup(db, 'DelQ4')
