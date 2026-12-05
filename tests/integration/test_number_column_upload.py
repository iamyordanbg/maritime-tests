"""Файл като F-3_ENG_0: номерата в колона A, въпросът в B, отговорите C–F; „Signal flag … means“ е въпрос без номер."""
import io
import os
import tempfile

import openpyxl
from openpyxl.drawing.image import Image as XlImage
from openpyxl.styles import Border, Font, Side
from PIL import Image

from app.routes.admin_tests_mgmt import parse_xls_colors
from app.services.upload_preview import count_import

BLUE = Font(color='FF0000FF')
THIN = Side(style='thin')
FRAME = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _save(wb):
    fd, path = tempfile.mkstemp(suffix='.xlsx')
    os.close(fd)
    wb.save(path)
    return path


def _png(color):
    buf = io.BytesIO(); Image.new('RGB', (30, 30), color).save(buf, 'PNG'); buf.seek(0)
    return XlImage(buf)


def _book(header=False):
    wb = openpyxl.Workbook(); ws = wb.active
    if header:
        ws.append(['No', 'Question', 'a', 'b', 'c', 'd'])
    ws.append([46, 'The lifeboat has to have fuel', '10 hours.', '12 hours.', '18 hours.', '24 hours.'])
    ws.append(['52.', 'What is an emergency at sea threatened?', 'Hypothermia.', 'Flu.', 'A broken limb.', 'Cold.'])
    r = ws.max_row + 1
    ws.cell(r, 2, 'Signal flag means')                              # ред без номер, една клетка
    for c, t in enumerate(['B - dangerous goods', 'A - diver down', 'H - pilot', 'Q - healthy'], start=3):
        ws.cell(r, c, t)
    ws.cell(r, 4).font = BLUE
    ws.add_image(_png((255, 0, 0)), f'B{r}')
    r2 = r + 1
    ws.cell(r2, 2, 'Signal flag')                                   # двуредов въпрос: „Signal flag“ + „means“, отговорите слети
    ws.cell(r2 + 1, 2, 'means')
    for c, t in enumerate(['B - dangerous goods', 'H - pilot', 'A - diver down', 'Q - healthy'], start=3):
        ws.cell(r2, c, t)
        ws.merge_cells(start_row=r2, start_column=c, end_row=r2 + 1, end_column=c)
    ws.cell(r2, 4).font = BLUE
    ws.add_image(_png((0, 0, 255)), f'B{r2}')
    ws.cell(ws.max_row + 1, 1, 52 + 2)
    ws.cell(ws.max_row, 2, 'Last question')
    for c, t in enumerate(['x1', 'x2', 'x3', 'x4'], start=3):
        ws.cell(ws.max_row, c, t)
    ws.cell(ws.max_row, 5).font = BLUE
    ws['A1'].border = FRAME
    return wb


def _parse(wb):
    path = _save(wb)
    try:
        return parse_xls_colors(path)
    finally:
        os.remove(path)


def test_question_is_column_b_numbers_are_not_questions_or_answers():
    qs = _parse(_book())
    assert [q['question'] for q in qs] == ['The lifeboat has to have fuel', 'What is an emergency at sea threatened?',
                                           'Signal flag means', 'Signal flag means', 'Last question']
    assert [o['text'] for o in qs[1]['options']] == ['Hypothermia.', 'Flu.', 'A broken limb.', 'Cold.']
    assert all(len(q['options']) == 4 for q in qs)
    assert not any(o['text'].strip().rstrip('.').isdigit() for q in qs for o in q['options'])


def test_first_row_is_a_question_when_it_already_holds_a_number():
    assert len(_parse(_book())) == 5
    assert len(_parse(_book(header=True))) == 5                       # заглавен ред с думи се пропуска


def test_unnumbered_signal_flag_rows_are_own_questions_each_with_its_picture():
    qs = _parse(_book())
    assert [bool(q.get('has_image')) for q in qs] == [False, False, True, True, False]
    assert qs[2]['options'][1]['isCorrect'] and qs[3]['options'][1]['isCorrect']
    assert qs.joined_rows == [{'id': 4, 'rows': [4, 5]}]               # „Signal flag“ + „means“ = един въпрос


def test_correct_answers_by_colour_and_nothing_is_missing():
    qs = _parse(_book())
    assert sorted(x['id'] for x in qs.no_correct) == [1, 2]            # първите два въпроса в примера нямат отбелязан верен
    counts = count_import(qs)
    assert counts['questions'] == 5


def _post(c, url, path, **form):
    with open(path, 'rb') as f:
        return c.post(url, data={'file': (f, 'F-3_ENG_0.xlsx'), 'tonnage': 'over_500', 'administration': 'BG', **form}, content_type='multipart/form-data')


def test_end_to_end_preview_upload_and_saved_questions(db, admin_user, app, tmp_path, monkeypatch):
    import json
    from app.models.test import Test
    from tests.integration.test_option_images import _login_admin
    path = tmp_path / 'numbered.xlsx'
    _book().save(path)
    c = _login_admin(app, admin_user)
    d = _post(c, '/admin/tests/preview', path).get_json()
    assert d['success'] and d['questions'] == 5 and d['pictures_total'] == 2 and d['question_pictures'] == 2
    r = _post(c, '/admin/tests/upload', path, title='Numbered', category='deck', level='Operational Level')
    assert r.status_code == 200 and r.get_json()['success'], r.get_data(as_text=True)
    t = Test.query.filter_by(title='Numbered').first()
    questions = json.loads(t.questions_json)
    assert len(questions) == 5 and t.question_count == 5
    assert [q['question'] for q in questions][1] == 'What is an emergency at sea threatened?'
    assert [o['text'] for o in questions[1]['options']] == ['Hypothermia.', 'Flu.', 'A broken limb.', 'Cold.']
    assert [q.get('has_image', False) for q in questions] == [False, False, True, True, False]
    page = c.get(f'/admin/tests/{t.id}/edit')
    assert page.status_code == 200 and b'What is an emergency at sea threatened?' in page.data
