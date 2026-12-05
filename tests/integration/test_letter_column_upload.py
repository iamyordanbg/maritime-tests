"""Колона „ВЕРЕН ОТГОВОР“ с букви (а/б/в/г): сверява се с оцветеното; при разминаване въпросът се пази за проверка."""
import os
import tempfile

import openpyxl
from openpyxl.styles import Font

from app.routes.admin_tests_mgmt import parse_xls_colors
from app.services.question_review import conflicted
from app.services.test_counters import card_counters

HEAD = ['NO', 'ВЪПРОС', 'ОТГОВОР_А', 'ОТГОВОР_Б', 'ОТГОВОР_В', 'ОТГОВОР_Г', 'ВЕРЕН ОТГОВОР']
RED = Font(color='FFFF0000')


def _parse(rows, marks=()):
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(HEAD)
    for r in rows:
        ws.append(r)
    for row, col in marks:
        ws.cell(row, col).font = RED
    fd, path = tempfile.mkstemp(suffix='.xlsx'); os.close(fd)
    wb.save(path)
    try:
        return parse_xls_colors(path)
    finally:
        os.remove(path)


ROWS = [[1, 'Q one', 'a1', 'a2', 'a3', 'a4', 'в'],
        [2, 'Q two', 'b1', 'b2', 'b3', 'b4', 'а'],
        [3, 'Q three', 'c1', 'c2', 'c3', 'c4', 'Г'],
        [4, 'Q four', 'd1', 'd2', 'd3', 'd4', None]]


def _correct(q):
    return [o['letter'] for o in q['options'] if o['isCorrect']]


def test_nothing_marked_letter_column_decides():
    qs = _parse(ROWS)
    assert [_correct(q) for q in qs] == [['c'], ['a'], ['d'], []]
    assert qs.conflicts == [] and conflicted(qs) == []
    assert [n['id'] for n in qs.no_correct] == [4]             # празна колона и нищо отбелязано = както преди


def test_marked_same_as_column_is_fine():
    qs = _parse(ROWS[:1], marks=[(2, 5)])                    # ред 2, колона E = отговор В
    assert _correct(qs[0]) == ['c'] and qs.conflicts == [] and 'conflict' not in qs[0]


def test_marked_differs_keeps_marked_and_flags_question():
    qs = _parse(ROWS[:2], marks=[(2, 3), (3, 6)])            # Q1 маркиран А (колона казва В); Q2 маркиран Г (колона казва А)
    assert [_correct(q) for q in qs] == [['a'], ['d']]
    assert [c['id'] for c in qs.conflicts] == [1, 2]
    assert qs[0]['conflict'] == {'marked': ['a'], 'column': 'c'}
    assert conflicted(qs) == [1, 2]
    assert qs.conflicts[0]['row'] == 2


def test_numbers_still_work_when_nothing_marked():
    qs = _parse([[1, 'Q', 'x', 'y', 'z', 'w', 3]])
    assert _correct(qs[0]) == ['c']


def _upload_file(c, rows, marks, title):
    import io
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(HEAD)
    for r in rows:
        ws.append(r)
    for row, col in marks:
        ws.cell(row, col).font = RED
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    r = c.post('/admin/tests/upload', data={'file': (buf, 'x.xlsx'), 'title': title, 'category': 'deck',
                                            'level': 'Operational Level', 'tonnage': 'over_500', 'administration': 'BG'}, content_type='multipart/form-data')
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()


def test_end_to_end_card_edit_page_and_confirming(db, admin_user, app):
    import json
    from app.models.test import Test
    from tests.integration.test_option_images import _login_admin, _cleanup
    c = _login_admin(app, admin_user)
    try:
        data = _upload_file(c, ROWS[:2], [(2, 3)], 'LetterConf')              # Q1 маркиран А, колоната казва В; Q2 — колоната решава
        assert data['conflicts'] and data['conflicts'][0]['id'] == 1
        t = Test.query.filter_by(title='LetterConf').first()
        assert [q.get('conflict') for q in t.get_questions()] == [{'marked': ['a'], 'column': 'c'}, None]
        page = c.get('/admin/tests').get_data(as_text=True)
        assert '1 not matching the answer column' in page
        edit = c.get(f'/admin/tests/{t.id}/edit').get_data(as_text=True)
        assert edit.count('et-conflict') == 1 and 'is not the one in the answer column (C)' in edit
        # админът не е потвърдил -> остава; потвърдил (conflict=false) -> пада
        qs = t.get_questions()
        for q in qs:
            q['conflict'] = bool(q.get('conflict'))
        assert c.post(f'/admin/tests/{t.id}/questions', json={'questions': qs}).get_json()['success']
        assert [bool(q.get('conflict')) for q in Test.query.get(t.id).get_questions()] == [True, False]
        qs[0]['conflict'] = False
        assert c.post(f'/admin/tests/{t.id}/questions', json={'questions': qs}).get_json()['success']
        assert not any(q.get('conflict') for q in Test.query.get(t.id).get_questions())
        assert 'not matching the answer column' not in c.get('/admin/tests').get_data(as_text=True)
    finally:
        _cleanup(db, 'LetterConf')


# --- формат с колона „ИЗОБРАЖЕНИЕ“ ---------------------------------------------------------------
BOLD = Font(bold=True)


def _image_layout(rows, bold=()):
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['ИЗОБРАЖЕНИЕ', 'QUESTION', 'ANSWER_1', 'ANSWER_2', 'ANSWER_3', 'ANSWER_4', 'CORRECT_ANSWER'])
    for r in rows:
        ws.append([None, *r])
    for row, col in bold:
        ws.cell(row, col).font = BOLD
    fd, path = tempfile.mkstemp(suffix='.xlsx'); os.close(fd)
    wb.save(path)
    return path


def _parse_path(path):
    try:
        return parse_xls_colors(path)
    finally:
        os.remove(path)


IMG_ROWS = [['Q1', 'a', 'b', 'c', 'd', 'в'], ['Q2', 'a', 'b', 'c', 'd', 2], ['Q3', 'a', 'b', 'c', 'd', 'а'], ['Q4', 'a', 'b', 'c', 'd', None]]


def test_image_layout_nothing_bold_column_decides():
    qs = _parse_path(_image_layout(IMG_ROWS))
    assert [_correct(q) for q in qs] == [['c'], ['b'], ['a'], []]
    assert qs.conflicts == [] and all('_ai' not in o for q in qs for o in q['options'])


def test_image_layout_bold_same_as_column_is_fine():
    qs = _parse_path(_image_layout(IMG_ROWS[:1], bold=[(2, 5)]))        # колона E = отговор 3 (в)
    assert _correct(qs[0]) == ['c'] and qs.conflicts == []


def test_image_layout_bold_differs_keeps_bold_and_flags():
    qs = _parse_path(_image_layout(IMG_ROWS[:3], bold=[(2, 3), (4, 5)]))   # Q1: bold А, колона В; Q3: bold В, колона А
    assert [_correct(q) for q in qs] == [['a'], ['b'], ['c']]
    assert [c['id'] for c in qs.conflicts] == [1, 3]
    assert qs[0]['conflict'] == {'marked': ['a'], 'column': 'c'} and 'conflict' not in qs[1]
