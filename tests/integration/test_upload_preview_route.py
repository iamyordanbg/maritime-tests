import io

import openpyxl
from openpyxl.drawing.image import Image as XImg
from openpyxl.styles import Font
from PIL import Image

from app.models.test import Test
from tests.integration.test_option_images import _login_admin


def _png():
    buf = io.BytesIO(); Image.new('RGB', (20, 20), 'red').save(buf, 'PNG'); buf.seek(0); return XImg(buf)


def _file(tmp_path):
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['ИЗОБРАЖЕНИЕ', 'QUESTION', 'ANSWER_1', 'ANSWER_2'])
    ws.append([None, 'Q1', 'a', 'b']); ws['C2'].font = Font(bold=True)
    ws.append([None, 'Q2', 'Фигура', 'b']); ws['D3'].font = Font(bold=True)
    for cell in ('A2', 'A3', 'C3'):
        img = _png(); img.anchor = cell; ws.add_image(img)
    p = tmp_path / 'p.xlsx'; wb.save(p); return p


def test_preview_counts_without_saving_anything(db, admin_user, app, tmp_path):
    c = _login_admin(app, admin_user)
    before = Test.query.count()
    with open(_file(tmp_path), 'rb') as f:
        r = c.post('/admin/tests/preview', data={'file': (f, 'p.xlsx')}, content_type='multipart/form-data')
    d = r.get_json()
    assert r.status_code == 200 and d['success']
    assert (d['questions'], d['question_pictures'], d['answer_pictures'], d['pictures_total']) == (2, 2, 1, 3)
    assert Test.query.count() == before


def test_preview_rejects_other_file_types_and_missing_file(db, admin_user, app):
    c = _login_admin(app, admin_user)
    r = c.post('/admin/tests/preview', data={'file': (io.BytesIO(b'x'), 'a.txt')}, content_type='multipart/form-data')
    assert r.status_code == 400
    assert c.post('/admin/tests/preview').status_code == 400


def test_preview_requires_admin(client):
    assert client.post('/admin/tests/preview').status_code in (302, 401, 403)


def test_preview_reports_text_boxes_separately_from_pictures(db, admin_user, app):
    import os
    fx = os.path.join(os.path.dirname(__file__), '..', 'fixtures', 'text_boxes_old.xls')
    c = _login_admin(app, admin_user)
    with open(fx, 'rb') as f:
        d = c.post('/admin/tests/preview', data={'file': (f, 'tb.xls')}, content_type='multipart/form-data').get_json()
    assert d['success'] and d['questions'] == 2 and d['pictures_total'] == 0
    assert (d['text_boxes_in_file'], d['text_boxes_in_answers'], d['text_boxes_unread']) == (2, 2, 0)
