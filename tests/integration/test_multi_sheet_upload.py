import io
import json

import openpyxl
from openpyxl.drawing.image import Image as XImg
from openpyxl.styles import Font
from PIL import Image

from app.models.test import Test
from tests.integration.test_option_images import _login_admin


def _png():
    buf = io.BytesIO(); Image.new('RGB', (20, 20), 'red').save(buf, 'PNG'); buf.seek(0); return XImg(buf)


def _book(tmp_path):
    """Лист 'Първи': 2 въпроса, 1 снимка. Лист 'Празен': без въпроси. Лист 'Трети': 3 въпроса, 3 снимки."""
    wb = openpyxl.Workbook()
    a = wb.active; a.title = 'Първи'
    a.append(['ИЗОБРАЖЕНИЕ', 'QUESTION', 'ANSWER_1', 'ANSWER_2'])
    a.append([None, 'Q1', 'a', 'b']); a['C2'].font = Font(bold=True)
    a.append([None, 'Q2', 'a', 'b']); a['D3'].font = Font(bold=True)
    img = _png(); img.anchor = 'A2'; a.add_image(img)
    wb.create_sheet('Празен')
    c = wb.create_sheet('Трети')
    c.append(['ИЗОБРАЖЕНИЕ', 'QUESTION', 'ANSWER_1', 'ANSWER_2'])
    for n in range(2, 5):
        c.append([None, f'T{n}', 'a', 'b']); c[f'C{n}'].font = Font(bold=True)
        img = _png(); img.anchor = f'A{n}'; c.add_image(img)
    p = tmp_path / 'multi.xlsx'; wb.save(p); return p


def _post(c, url, path, **form):
    with open(path, 'rb') as f:
        return c.post(url, data={'file': (f, path.name), 'tonnage': 'over_500', 'administration': 'BG', **form}, content_type='multipart/form-data')


def test_preview_lists_every_sheet_with_its_own_counts(db, admin_user, app, tmp_path):
    c = _login_admin(app, admin_user)
    d = _post(c, '/admin/tests/preview', _book(tmp_path)).get_json()
    sheets = {s['name']: s for s in d['sheets']}
    assert list(sheets) == ['Първи', 'Празен', 'Трети']
    assert (sheets['Първи']['questions'], sheets['Първи']['pictures_total']) == (2, 1)
    assert sheets['Празен']['questions'] == 0
    assert (sheets['Трети']['questions'], sheets['Трети']['pictures_total']) == (3, 3)
    assert (d['questions'], d['pictures_total']) == (5, 4)          # общо за листовете с въпроси


def test_preview_counts_pictures_in_answers_per_sheet(db, admin_user, app, tmp_path):
    """Лист 'А': 1 снимка във въпрос + 2 в отговори. Лист 'Б': само във въпрос (0 в отговори)."""
    wb = openpyxl.Workbook()
    a = wb.active; a.title = 'А'
    a.append(['ИЗОБРАЖЕНИЕ', 'QUESTION', 'ANSWER_1', 'ANSWER_2'])
    a.append([None, 'Q1', None, None]); a['C2'].font = Font(bold=True)
    for anchor in ('A2', 'C2', 'D2'):
        img = _png(); img.anchor = anchor; a.add_image(img)
    b = wb.create_sheet('Б')
    b.append(['ИЗОБРАЖЕНИЕ', 'QUESTION', 'ANSWER_1', 'ANSWER_2'])
    b.append([None, 'Q2', 'a', 'b']); b['C2'].font = Font(bold=True)
    img = _png(); img.anchor = 'A2'; b.add_image(img)
    p = tmp_path / 'ans.xlsx'; wb.save(p)
    c = _login_admin(app, admin_user)
    sheets = {s['name']: s for s in _post(c, '/admin/tests/preview', p).get_json()['sheets']}
    assert (sheets['А']['question_pictures'], sheets['А']['answer_pictures'], sheets['А']['pictures_total']) == (1, 2, 3)
    assert (sheets['Б']['question_pictures'], sheets['Б']['answer_pictures'], sheets['Б']['pictures_total']) == (1, 0, 1)


def test_upload_each_selected_sheet_becomes_its_own_test(db, admin_user, app, tmp_path):
    c = _login_admin(app, admin_user)
    r = _post(c, '/admin/tests/upload', _book(tmp_path), title='Book', category='deck',
              level='Operational Level', sheets=json.dumps([0, 2])).get_json()
    assert r['success'] and r['total'] == 5
    assert [t['title'] for t in r['tests']] == ['Book - Първи', 'Book - Трети']
    assert [t['images_saved'] for t in r['tests']] == [1, 3]
    assert Test.query.filter_by(title='Book - Трети').first().question_count == 3


def test_upload_empty_sheet_is_skipped_and_taken_title_gets_number(db, admin_user, app, tmp_path):
    c = _login_admin(app, admin_user)
    p = _book(tmp_path)
    _post(c, '/admin/tests/upload', p, title='Dup', category='deck', level='Operational Level', sheets='[0,1]')
    r = _post(c, '/admin/tests/upload', p, title='Dup', category='deck', level='Operational Level',
              sheets='[0,2]').get_json()
    assert [t['title'] for t in r['tests']] == ['Dup - Първи (1)', 'Dup - Трети']
    r = _post(c, '/admin/tests/upload', p, title='X', category='deck', level='Operational Level',
              sheets='[1,2]').get_json()
    assert r['skipped'] == ['Празен'] and len(r['tests']) == 1


def test_upload_one_sheet_of_many_is_titled_with_its_sheet_name(db, admin_user, app, tmp_path):
    c = _login_admin(app, admin_user)
    r = _post(c, '/admin/tests/upload', _book(tmp_path), title='Only', category='deck',
              level='Operational Level', sheets='[2]').get_json()
    assert r['success'] and r['total'] == 3 and r['title'] == 'Only - Трети' and r['tests'][0]['images_saved'] == 3


def test_upload_bad_sheet_index_and_bad_list(db, admin_user, app, tmp_path):
    c = _login_admin(app, admin_user)
    p = _book(tmp_path)
    assert _post(c, '/admin/tests/upload', p, title='B', sheets='[0,9]').status_code == 400
    assert _post(c, '/admin/tests/upload', p, title='B', sheets='nope').status_code == 400


def test_upload_single_sheet_file_keeps_the_title(db, admin_user, app, tmp_path):
    c = _login_admin(app, admin_user)
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['ИЗОБРАЖЕНИЕ', 'QUESTION', 'ANSWER_1', 'ANSWER_2'])
    ws.append([None, 'Q1', 'a', 'b']); ws['C2'].font = Font(bold=True)
    p = tmp_path / 'one.xlsx'; wb.save(p)
    r = _post(c, '/admin/tests/upload', p, title='Solo', category='deck', level='Operational Level',
              sheets='[0]').get_json()
    assert r['success'] and r['title'] == 'Solo' and r['total'] == 1
