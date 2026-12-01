"""Редактор: Edit на въпрос/отговор — смяна, махане и преместване на снимка (в базата и в R2), съгласувани флагове."""
import io
import json

from PIL import Image

from app.models.result import TestResult
from app.models.test import Test, TestImage
from app.utils import r2_storage
from app.utils.images import option_image_id
from tests.integration.test_option_images import _login_admin


def _png(color=(200, 30, 30), size=(12, 9)):
    buf = io.BytesIO(); Image.new('RGB', size, color).save(buf, 'PNG')
    return buf.getvalue()


def _make_test(db, title):
    questions = [{'id': 1, 'question': 'First', 'options': [{'letter': c, 'text': c, 'isCorrect': c == 'a'} for c in 'abcd']},
                 {'id': 2, 'question': 'Second', 'options': [{'letter': c, 'text': c, 'isCorrect': c == 'b'} for c in 'abcd']}]
    t = Test(title=title, category='deck', level='Operational Level', tonnage='over_500',
             questions_json=json.dumps(questions), question_count=2, is_demo=False)
    db.session.add(t); db.session.commit()
    return t


def _cleanup(db, title):
    for t in Test.query.filter_by(title=title).all():
        TestResult.query.filter_by(test_id=t.id).delete(); TestImage.query.filter_by(test_id=t.id).delete()
        db.session.delete(t)
    db.session.commit()


def _post(c, t, qid, tail, **kw):
    return c.post(f'/admin/tests/{t.id}/questions/{qid}/picture{tail}', **kw)


def _upload(c, t, qid, target, data=None, name='p.png'):
    return _post(c, t, qid, '', data={'file': (io.BytesIO(data if data is not None else _png()), name), 'target': target},
                 content_type='multipart/form-data')


def _flags(t):
    qs = Test.query.get(t.id).get_questions()
    return [(q['id'], bool(q.get('has_image')), [i for i, o in enumerate(q['options']) if o.get('has_image')]) for q in qs]


def _rows(t):
    return sorted(r.question_id for r in TestImage.query.filter_by(test_id=t.id).all())


def test_editor_has_an_edit_button_on_every_question_and_answer(db, admin_user, app):
    c = _login_admin(app, admin_user); t = _make_test(db, 'EditBtns')
    try:
        html = c.get(f'/admin/tests/{t.id}/edit').get_data(as_text=True)
        assert html.count('class="et-edit-btn"') == 2 + 8                       # 2 въпроса + 8 отговора
        assert 'id="et-edit-modal"' in html and 'js/admin_edit_item.js' in html and 'css/admin-edit-item.css' in html
        assert 'onclick=' not in html
    finally:
        _cleanup(db, 'EditBtns')


def test_set_replace_move_and_remove_keep_rows_and_flags_in_step(db, admin_user, app):
    c = _login_admin(app, admin_user); t = _make_test(db, 'EditPics')
    try:
        r = _upload(c, t, 1, '2')                                                # снимка на отговор c) на въпрос 1
        assert r.status_code == 200 and r.get_json()['pictures']['options'][2] and r.get_json()['pictures']['q'] is None
        assert _rows(t) == [option_image_id(1, 2)] and _flags(t) == [(1, False, [2]), (2, False, [])]

        r = _upload(c, t, 1, '2', _png((0, 255, 0)))                             # смяна
        assert r.status_code == 200 and _rows(t) == [option_image_id(1, 2)]      # пак един запис

        r = _post(c, t, 1, '/move', json={'from': '2', 'to': 'q'})               # от отговора към въпроса (случаят от PDF)
        pics = r.get_json()['pictures']
        assert r.status_code == 200 and pics['q'] and pics['options'] == [None] * 4
        assert _rows(t) == [1] and _flags(t) == [(1, True, []), (2, False, [])]

        r = _post(c, t, 1, '/move', json={'from': 'q', 'to': '0'})               # и обратно, към отговор a)
        assert r.status_code == 200 and _rows(t) == [option_image_id(1, 0)] and _flags(t)[0] == (1, False, [0])

        r = _post(c, t, 1, '/remove', json={'target': '0'})
        assert r.status_code == 200 and _rows(t) == [] and _flags(t) == [(1, False, []), (2, False, [])]
    finally:
        _cleanup(db, 'EditPics')


def test_move_refuses_an_occupied_place_and_changes_nothing(db, admin_user, app):
    c = _login_admin(app, admin_user); t = _make_test(db, 'EditBusy')
    try:
        _upload(c, t, 1, 'q'); _upload(c, t, 1, '1')
        r = _post(c, t, 1, '/move', json={'from': '1', 'to': 'q'})
        assert r.status_code == 400 and 'already has a picture' in r.get_json()['error']
        assert _rows(t) == sorted([1, option_image_id(1, 1)]) and _flags(t)[0] == (1, True, [1])
        r = _post(c, t, 1, '/move', json={'from': '3', 'to': 'q'})               # няма какво да се мести
        assert r.status_code == 400 and 'no picture' in r.get_json()['error']
    finally:
        _cleanup(db, 'EditBusy')


def test_bad_input_is_refused(db, admin_user, app):
    c = _login_admin(app, admin_user); t = _make_test(db, 'EditBad')
    try:
        assert _upload(c, t, 1, 'q', b'not a picture').status_code == 400
        assert _upload(c, t, 1, 'q', b'').status_code == 400
        assert _upload(c, t, 1, '9').status_code == 400                          # няма такъв отговор
        assert _upload(c, t, 1, 'x').status_code == 400
        assert _upload(c, t, 99, 'q').status_code == 400                         # няма такъв въпрос
        assert _post(c, t, 1, '/move', json={'from': 'q', 'to': 'q'}).status_code == 400
        assert _rows(t) == [] and _flags(t) == [(1, False, []), (2, False, [])]
    finally:
        _cleanup(db, 'EditBad')


def test_only_admins_can_change_pictures(db, admin_user, app):
    t = _make_test(db, 'EditAuth')
    try:
        c = app.test_client()
        r = _upload(c, t, 1, 'q')
        assert r.status_code in (302, 401, 403) and _rows(t) == []
    finally:
        _cleanup(db, 'EditAuth')


def test_saving_text_after_a_picture_change_keeps_the_picture(db, admin_user, app):
    c = _login_admin(app, admin_user); t = _make_test(db, 'EditSave')
    try:
        _upload(c, t, 2, '3'); _post(c, t, 2, '/move', json={'from': '3', 'to': 'q'})
        qs = Test.query.get(t.id).get_questions()
        qs[1]['question'] = 'Second (corrected)'; qs[1]['options'][0]['text'] = 'fixed a'
        for q in qs:                                                              # редакторът праща само текст и верен отговор
            q.pop('has_image', None)
            for o in q['options']:
                o.pop('has_image', None)
        assert c.post(f'/admin/tests/{t.id}/questions', json={'questions': qs}).status_code == 200
        saved = Test.query.get(t.id).get_questions()[1]
        assert saved['question'] == 'Second (corrected)' and saved['options'][0]['text'] == 'fixed a' and saved.get('has_image')
        html = c.get(f'/admin/tests/{t.id}/edit').get_data(as_text=True)
        assert 'class="et-q-pic"><img' in html                                    # снимката се показва под въпроса
    finally:
        _cleanup(db, 'EditSave')


class FakeS3:
    """Записва какво е в „R2“ (ключ -> байтове) и какви операции са правени."""
    def __init__(self):
        self.objects, self.log = {}, []

    def put_object(self, Bucket, Key, Body, **kw):
        self.objects[Key] = Body; self.log.append(('put', Key))

    def copy_object(self, Bucket, Key, CopySource):
        self.objects[Key] = self.objects[CopySource['Key']]; self.log.append(('copy', CopySource['Key'], Key))

    def delete_object(self, Bucket, Key):
        self.objects.pop(Key, None); self.log.append(('delete', Key))


def _fake_r2(monkeypatch):
    fake = FakeS3()
    for k, v in {'R2_ACCOUNT_ID': 'a', 'R2_ACCESS_KEY_ID': 'b', 'R2_SECRET_ACCESS_KEY': 'c', 'R2_BUCKET_NAME': 'bk',
                 'R2_PUBLIC_URL': 'https://img.example'}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(r2_storage, '_client', fake)
    return fake


def test_r2_set_move_and_remove_use_the_right_keys(db, admin_user, app, monkeypatch):
    fake = _fake_r2(monkeypatch)
    c = _login_admin(app, admin_user); t = _make_test(db, 'EditR2')
    try:
        k_opt, k_q = f'tests/{t.id}/questions/{option_image_id(1, 1)}.png', f'tests/{t.id}/questions/1.png'
        r = _upload(c, t, 1, '1')
        assert r.status_code == 200 and set(fake.objects) == {k_opt}
        assert r.get_json()['pictures']['options'][1] == f'https://img.example/{k_opt}'
        r = _post(c, t, 1, '/move', json={'from': '1', 'to': 'q'})
        assert r.status_code == 200 and set(fake.objects) == {k_q}               # копирано към новия ключ, старият е изтрит
        assert ('copy', k_opt, k_q) in fake.log and ('delete', k_opt) in fake.log
        assert TestImage.query.filter_by(test_id=t.id).one().r2_key == k_q
        assert r.get_json()['pictures']['q'] == f'https://img.example/{k_q}'
        r = _post(c, t, 1, '/remove', json={'target': 'q'})
        assert r.status_code == 200 and fake.objects == {} and _rows(t) == []
    finally:
        _cleanup(db, 'EditR2')


def test_r2_failed_move_changes_nothing(db, admin_user, app, monkeypatch):
    fake = _fake_r2(monkeypatch)
    c = _login_admin(app, admin_user); t = _make_test(db, 'EditR2Fail')
    try:
        _upload(c, t, 1, '0')

        def boom(**kw):
            raise RuntimeError('R2 down')
        monkeypatch.setattr(fake, 'copy_object', boom)
        r = _post(c, t, 1, '/move', json={'from': '0', 'to': 'q'})
        assert r.status_code == 400 and 'Nothing was changed' in r.get_json()['error']
        assert _rows(t) == [option_image_id(1, 0)] and _flags(t)[0] == (1, False, [0])
    finally:
        _cleanup(db, 'EditR2Fail')
