"""Стар формат (въпрос в колона A, без колона за снимки): верният отговор е УДЕБЕЛЕНИЯТ (.xls и .xlsx), цветът работи както преди."""
import os
import openpyxl
from openpyxl.styles import Font
from app.routes.admin_tests_mgmt import parse_xls_colors
from app.services.test_import_images import mark_correct_by_bold

FIX = os.path.join(os.path.dirname(__file__), '..', 'fixtures')
EXPECTED = [2, 0, 3, 1]


def _correct_positions(qs):
    return [next(i for i, o in enumerate(q['options']) if o['isCorrect']) for q in qs]


def test_xls_bold_correct_answers():
    qs = parse_xls_colors(os.path.join(FIX, 'old_format_bold.xls'))
    assert len(qs) == 4 and _correct_positions(qs) == EXPECTED
    assert all('_bold' not in o for q in qs for o in q['options'])


def _xlsx(tmp_path, bold_idx, color_idx=None, all_bold=False):
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['QUESTION', 'ANSWER_1', 'ANSWER_2', 'ANSWER_3', 'ANSWER_4'])
    ws.append(['Q', 'a', 'b', 'c', 'd'])
    for c in range(2, 6):
        if all_bold or c - 2 == bold_idx: ws.cell(2, c).font = Font(bold=True)
    if color_idx is not None: ws.cell(2, 2 + color_idx).font = Font(color='FFFF0000')
    p = tmp_path / 'o.xlsx'; wb.save(p); return str(p)


def test_xlsx_bold_correct_answer(tmp_path):
    assert _correct_positions(parse_xls_colors(_xlsx(tmp_path, 2))) == [2]


def test_colour_still_wins_over_bold(tmp_path):
    assert _correct_positions(parse_xls_colors(_xlsx(tmp_path, 1, color_idx=3))) == [3]


def test_all_bold_is_not_a_marking(tmp_path):
    qs = parse_xls_colors(_xlsx(tmp_path, 0, all_bold=True))
    assert not any(o['isCorrect'] for o in qs[0]['options'])      # не се налучква първият: въпросът чака ръчно отбелязване
    assert [n['id'] for n in qs.no_correct] == [1]


def test_helper_ignores_partial_none():
    opts = [{'isCorrect': False, '_bold': False} for _ in range(3)]
    mark_correct_by_bold(opts)
    assert not any(o['isCorrect'] for o in opts)


def test_old_format_columns_by_header():
    from app.services.test_import_images import old_format_columns, is_marked_xls_colour
    assert old_format_columns(['CODE', 'QUESTION', 'ANSWER_1', 'ANSWER_2'], 4) == (1, [2, 3], True)
    assert old_format_columns(['x', 'y'], 2) == (0, [1], False)
    assert not is_marked_xls_colour(32767) and not is_marked_xls_colour(8) and is_marked_xls_colour(12)


def test_correct_answer_column_wins_over_colours():
    from app.services.test_import_images import correct_answer_column, apply_correct_number
    assert correct_answer_column(['NO', 'QUESTION', 'ANSWER_1', 'CORRECT_ANSWER']) == 3
    assert correct_answer_column(['QUESTION', 'ANSWER_1']) is None
    opts = [{'isCorrect': True, '_ai': 0}, {'isCorrect': True, '_ai': 1}, {'isCorrect': False, '_ai': 2}]
    assert apply_correct_number(opts, 3.0) and [o['isCorrect'] for o in opts] == [False, False, True]
    assert not apply_correct_number(opts, '') and not apply_correct_number(opts, 9)
