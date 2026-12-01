"""Двуредови въпроси в Excel (слети отговори / рамка): един въпрос, снимките към него, известия за малко отговори."""
import io
import os
import tempfile

import openpyxl
from openpyxl.drawing.image import Image as XlImage
from openpyxl.styles import Border, Font, Side
from PIL import Image

from app.routes.admin_tests_mgmt import parse_xls_colors
from app.services.upload_preview import count_import
from tests.integration.test_option_images import _login_admin

BLUE = Font(color='FF0000FF')
THIN = Side(style='thin')


def _save(wb, suffix='.xlsx'):
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    wb.save(path)
    return path


def _png():
    buf = io.BytesIO(); Image.new('RGB', (8, 8), (200, 30, 30)).save(buf, 'PNG'); buf.seek(0)
    return XlImage(buf)


def _merged_book():
    """Без заглавен ред (като F-3): 1 нормален въпрос, 1 двуредов със слети отговори, 1 с разделен отговор „а“ и само 2 отговора."""
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['Question', 'A', 'B', 'C', 'D'])                      # ред 1 е заглавие (както във всички файлове в стария формат)
    ws.append(['Normal question', 'a1', 'a2', 'a3', 'a4']); ws['C2'].font = BLUE
    ws.append(['Signal flag ', 'b1', 'b2', 'b3', 'b4']); ws['D3'].font = BLUE
    ws.append([' means '])
    for col in 'BCDE':
        ws.merge_cells(f'{col}3:{col}4')
    ws.append(['Other flag', 'P in port', 'H pilot'])
    ws.append(['  means', 'at sea'])
    ws['B5'].font = BLUE; ws['B6'].font = BLUE
    ws.merge_cells('C5:C6')
    ws.append(['Last question', 'x1', 'x2', 'x3', 'x4']); ws['B7'].font = BLUE
    return wb


def test_merged_answers_make_one_question_and_split_answer_is_glued():
    path = _save(_merged_book())
    try:
        qs = parse_xls_colors(path)
    finally:
        os.remove(path)
    assert [q['question'] for q in qs] == ['Normal question', 'Signal flag means', 'Other flag means', 'Last question']
    assert [len(q['options']) for q in qs] == [4, 4, 2, 4]
    assert [o['text'] for o in qs[1]['options']] == ['b1', 'b2', 'b3', 'b4']
    assert qs[1]['options'][2]['isCorrect'] and not qs[1]['options'][0]['isCorrect']
    assert qs[2]['options'][0]['text'] == 'P in port at sea' and qs[2]['options'][0]['isCorrect']     # две клетки = един отговор
    assert qs.no_correct == []                                                                          # нищо без верен отговор
    assert qs.joined_rows == [{'id': 2, 'rows': [3, 4]}, {'id': 3, 'rows': [5, 6]}]
    assert qs.few_answers == [{'id': 3, 'row': 5, 'count': 2, 'usual': 4}]      # обичайното (4) е от файла, не вписано
    counts = count_import(qs)
    assert counts['questions'] == 4 and counts['questions_joined'] == 2 and counts['questions_few_answers'] == 1


def test_usual_answer_count_follows_the_file_not_a_fixed_number():
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['Question', 'A', 'B', 'C'])
    for i in range(4):
        ws.append([f'Q{i}', 'a', 'b', 'c']); ws.cell(i + 2, 2).font = BLUE
    ws.append(['Short', 'a', 'b']); ws['B6'].font = BLUE
    path = _save(wb)
    try:
        qs = parse_xls_colors(path)
    finally:
        os.remove(path)
    assert qs.few_answers == [{'id': 5, 'row': 6, 'count': 2, 'usual': 3}]


def test_picture_in_the_continuation_row_belongs_to_the_whole_question():
    wb = _merged_book(); ws = wb.active
    img = _png(); ws.add_image(img, 'A4')                 # снимка на реда на продължението („means“)
    path = _save(wb)
    try:
        qs = parse_xls_colors(path)
    finally:
        os.remove(path)
    assert len(qs) == 4 and qs[1].get('has_image') and qs[1]['_image_data']
    assert not qs[0].get('has_image') and not qs[2].get('has_image')
    assert qs.picture_stats == {'question': 1, 'answer': 0} and qs.pictures_in_file == 1


def _framed_book(framed, line_between):
    """Двуредов въпрос БЕЗ слети клетки: втората част няма отговори; рамка около таблицата (framed) и дали има линия между редовете."""
    wb = openpyxl.Workbook(); ws = wb.active
    rows = [['Question', 'A', 'B', 'C', 'D'], ['Normal', 'a', 'b', 'c', 'd'], ['Flag', 'a', 'b', 'c', 'd'], ['  means'], ['Last', 'a', 'b', 'c', 'd']]
    for r in rows:
        ws.append(r)
    for i in (2, 3, 5):
        ws.cell(i, 2).font = BLUE
    if framed:
        for r in range(1, 6):
            side = {'left': THIN, 'right': THIN, 'top': THIN, 'bottom': THIN}
            if not line_between and r == 3:
                side['bottom'] = Side(style=None)
            if not line_between and r == 4:
                side['top'] = Side(style=None)
            ws.cell(r, 1).border = Border(**side)
    return wb


def _parse(wb):
    path = _save(wb)
    try:
        return parse_xls_colors(path)
    finally:
        os.remove(path)


def test_frame_without_a_line_joins_the_rows():
    qs = _parse(_framed_book(framed=True, line_between=False))
    assert [q['question'] for q in qs] == ['Normal', 'Flag means', 'Last'] and qs.joined_rows == [{'id': 2, 'rows': [3, 4]}]


def test_a_line_between_the_rows_keeps_them_separate_and_warns_about_the_empty_one():
    qs = _parse(_framed_book(framed=True, line_between=True))
    assert [q['question'] for q in qs] == ['Normal', 'Flag', 'means', 'Last'] and not qs.joined_rows
    assert qs.few_answers == [{'id': 3, 'row': 4, 'count': 0, 'usual': 4}]
    assert qs.no_correct == []        # без отговори — не се брои като „без верен“ (няма какво да се избере)


def test_table_without_any_frame_keeps_one_row_one_question():
    qs = _parse(_framed_book(framed=False, line_between=False))
    assert [q['question'] for q in qs] == ['Normal', 'Flag', 'means', 'Last'] and not qs.joined_rows
    assert qs.few_answers == [{'id': 3, 'row': 4, 'count': 0, 'usual': 4}]


def test_image_layout_joins_two_row_questions_too():
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['ИЗОБРАЖЕНИЕ', 'QUESTION', 'ANSWER_1', 'ANSWER_2', 'ANSWER_3', 'ANSWER_4'])
    ws.append([None, 'Normal', 'a', 'b', 'c', 'd']); ws['C2'].font = Font(bold=True)
    ws.append([None, 'Flag', 'a', 'b', 'c', 'd']); ws['D3'].font = Font(bold=True)
    ws.append([None, 'means'])
    for col in 'CDEF':
        ws.merge_cells(f'{col}3:{col}4')
    ws.add_image(_png(), 'A4')
    qs = _parse(wb)
    assert [q['question'] for q in qs] == ['Normal', 'Flag means'] and qs.few_answers == []
    assert qs[1]['options'][1]['isCorrect'] and qs[1]['_image_data'] and qs.joined_rows == [{'id': 2, 'rows': [3, 4]}]


def test_image_layout_reports_a_row_with_no_answers_that_cannot_be_imported():
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['ИЗОБРАЖЕНИЕ', 'QUESTION', 'ANSWER_1', 'ANSWER_2', 'ANSWER_3'])
    ws.append([None, 'Normal', 'a', 'b', 'c']); ws['C2'].font = Font(bold=True)
    ws.append([None, 'Empty one'])
    qs = _parse(wb)
    assert len(qs) == 1 and qs.few_answers == [{'id': None, 'row': 3, 'count': 0, 'usual': 3}]


def test_xls_two_row_question_is_joined():
    here = os.path.join(os.path.dirname(__file__), '..', 'fixtures', 'two_row_questions.xls')
    qs = parse_xls_colors(here)
    assert [q['question'] for q in qs] == ['Normal question', 'Signal flag means', 'Other flag means', 'Last question']
    assert [len(q['options']) for q in qs] == [4, 4, 2, 4]
    assert qs[2]['options'][0]['text'] == 'P in port at sea' and qs[2]['options'][0]['isCorrect']
    assert qs.few_answers == [{'id': 3, 'row': 5, 'count': 2, 'usual': 4}] and qs.joined_rows == [{'id': 2, 'rows': [3, 4]}, {'id': 3, 'rows': [5, 6]}]


def test_preview_and_upload_report_the_same_notes(db, admin_user, app):
    c = _login_admin(app, admin_user)
    path = _save(_merged_book())
    data = open(path, 'rb').read(); os.remove(path)
    r = c.post('/admin/tests/preview', data={'file': (io.BytesIO(data), 'x.xlsx')}, content_type='multipart/form-data')
    d = r.get_json()
    assert r.status_code == 200 and d['questions'] == 4 and d['questions_joined'] == 2
    assert d['questions_few_answers'] == 1 and d['sheets'][0]['few_answers'] == [{'id': 3, 'row': 5, 'count': 2, 'usual': 4}]
