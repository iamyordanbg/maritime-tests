"""Answer pictures: stored per option, injected as opt['image'], shown inside the option; question picture stays under the question."""
import io
import json
import re
import openpyxl
from openpyxl.drawing.image import Image as XImg
from openpyxl.styles import Font
from PIL import Image
from app.models.test import Test, TestImage
from app.models.result import TestResult
from app.utils.images import inject_images, option_image_id


def _png(color):
    buf = io.BytesIO(); Image.new('RGB', (40, 30), color).save(buf, 'PNG'); buf.seek(0)
    return XImg(buf)


def _xlsx():
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['ИЗОБРАЖЕНИЕ', 'QUESTION', 'ANSWER_1', 'ANSWER_2', 'ANSWER_3', 'ANSWER_4', 'CORRECT_ANSWER'])
    ws.append([None, 'Plain question', 'a', 'b', 'c', 'd', 'а'])
    ws.append([None, 'Which figure?', 'Фигура', 'Фигура', 'Фигура', 'Фигура', 'б'])
    ws['C2'].font = Font(bold=True); ws['D3'].font = Font(bold=True)
    q = _png('red'); q.anchor = 'A3'; ws.add_image(q)
    for col, color in zip('CDEF', ('green', 'blue', 'yellow', 'black')):
        i = _png(color); i.anchor = f'{col}3'; ws.add_image(i)
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return buf


def _login_admin(app, admin_user):
    c = app.test_client()
    with c.session_transaction() as s:
        s['user_id'] = admin_user.id; s['is_admin'] = True
    return c


def _upload(c, title='OptImg'):
    r = c.post('/admin/tests/upload', data={'file': (_xlsx(), 'x.xlsx'), 'title': title, 'category': 'deck',
                                            'level': 'Operational Level', 'tonnage': 'over_500', 'administration': 'BG'}, content_type='multipart/form-data')
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()


def _cleanup(db, title):
    t = Test.query.filter_by(title=title).first()
    if t:
        TestResult.query.filter_by(test_id=t.id).delete()
        TestImage.query.filter_by(test_id=t.id).delete()
        db.session.delete(t); db.session.commit()


def test_upload_stores_question_and_option_images(db, admin_user, app):
    c = _login_admin(app, admin_user)
    try:
        data = _upload(c)
        assert data['total'] == 2 and data['images_expected'] == data['images_saved'] == 5      # 1 въпросна + 4 на отговори
        t = Test.query.filter_by(title='OptImg').first()
        ids = {r.question_id for r in TestImage.query.filter_by(test_id=t.id).all()}
        assert ids == {2} | {option_image_id(2, k) for k in range(4)}
        qs = t.get_questions()
        assert qs[1]['has_image'] and [o.get('has_image') for o in qs[1]['options']] == [True] * 4
        assert not qs[0].get('has_image') and not any(o.get('has_image') for o in qs[0]['options'])
        assert [o['text'] for o in qs[1]['options']] == ['Фигура'] * 4
        injected = inject_images(t.id, t.get_questions())
        assert injected[1]['image'].startswith(f'/qimage/{t.id}/2.')
        assert [o['image'].split('/')[-1].split('.')[0] for o in injected[1]['options']] == [str(option_image_id(2, k)) for k in range(4)]
        assert 'image' not in injected[0]
        # картинките се сервират през същия маршрут
        assert c.get(injected[1]['options'][2]['image']).status_code == 200
    finally:
        _cleanup(db, 'OptImg')


def test_pages_show_question_image_and_option_images(db, admin_user, app):
    c = _login_admin(app, admin_user)
    try:
        _upload(c)
        t = Test.query.filter_by(title='OptImg').first()
        html = c.get(f'/test/{t.id}').get_data(as_text=True)
        assert html.count('class="opt-image"') == 4 and html.count('q-image') >= 1
        assert 'css/option-image.css' in html and 'js/option-image.js' in html
        sim = c.get(f'/test/{t.id}/simulator').get_data(as_text=True)
        m = re.search(r'questions: (\[.*?\]),\s*isFreePlanJs', sim, re.S)
        qs = {q['id']: q for q in json.loads(m.group(1))}
        assert all(o.get('image') for o in qs[2]['options']) and qs[2]['image']
        assert not any(o.get('image') for o in qs[1]['options'])
        assert 'js/option-image.js' in sim and 'css/option-image.css' in sim
        r = TestResult(user_id=admin_user.id, test_id=t.id, test_type='test', score=1, total=2, percent=50,
                       answers_json=json.dumps({'1': 0, '2': 1}), question_ids_json=json.dumps([1, 2]))
        db.session.add(r); db.session.commit()
        review = c.get(f'/result/{r.id}')
        review_html = review.get_data(as_text=True)
        assert review.status_code == 200 and review_html.count('class="opt-image"') == 4
        admin = c.get(f'/admin/results/{r.id}').get_data(as_text=True)
        assert admin.count('class="opt-image"') == 4
        edit = c.get(f'/admin/tests/{t.id}/edit').get_data(as_text=True)
        assert edit.count('opt-image') >= 4
    finally:
        _cleanup(db, 'OptImg')


def test_editor_save_keeps_option_images(db, admin_user, app):
    c = _login_admin(app, admin_user)
    try:
        _upload(c)
        t = Test.query.filter_by(title='OptImg').first()
        edited = [{'id': q['id'], 'question': q['question'] + ' (edited)',
                   'options': [{'letter': o['letter'], 'text': o['text'], 'isCorrect': o['isCorrect']} for o in q['options']]}
                  for q in t.get_questions()]
        r = c.post(f'/admin/tests/{t.id}/questions', json={'questions': edited})
        assert r.status_code == 200
        db.session.expire_all()
        qs = Test.query.get(t.id).get_questions()
        assert qs[1]['has_image'] and [o.get('has_image') for o in qs[1]['options']] == [True] * 4
        assert qs[1]['question'].endswith('(edited)')
    finally:
        _cleanup(db, 'OptImg')
