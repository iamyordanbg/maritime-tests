"""Заглавен ред с ОТГОВОР а), б)... : данните се четат от реда под него (старият формат, .xls и .xlsx)."""
import openpyxl
from openpyxl.styles import Font
from app.routes.admin_tests_mgmt import parse_xls_colors
from app.services.test_import_images import first_data_row
import os

FIXTURE = os.path.join(os.path.dirname(__file__), '..', 'fixtures', 'xls_with_images.xls')
REAL_LIKE = [['A-II-2 - Капитан', '', '', '', ''], ['ВЪПРОС', 'ОТГОВОР а)', 'ОТГОВОР б)', 'ОТГОВОР в)', 'ОТГОВОР г)'],
             ['Real question', 'x', 'y', 'z', 'w']]


def test_first_data_row_rules():
    assert first_data_row(REAL_LIKE) == 2                                            # заглавие в ред 2 -> данни от ред 3
    assert first_data_row([['QUESTION', 'ANSWER_1', 'ANSWER_2'], ['q', 'a', 'b']]) == 1   # заглавие в ред 1 -> както преди
    assert first_data_row([['Q', 'A', 'B'], ['q', 'a', 'b']]) == 1                    # няма заглавие с ОТГОВОР -> както преди
    assert first_data_row([['t'], ['Real question', 'ОТГОВОР за всички', 'b']]) == 1  # само един отговор с тази дума -> не е заглавие
    assert first_data_row([]) == 1


def _xlsx(tmp_path, rows):
    wb = openpyxl.Workbook(); ws = wb.active
    for r in rows: ws.append(r)
    path = tmp_path / 'h.xlsx'; wb.save(path)
    return str(path)


def test_xlsx_title_plus_header_rows_are_skipped(tmp_path):
    qs = parse_xls_colors(_xlsx(tmp_path, REAL_LIKE))
    assert [q['question'] for q in qs] == ['Real question']


def test_xlsx_header_only_in_row1_unchanged(tmp_path):
    qs = parse_xls_colors(_xlsx(tmp_path, [['ВЪПРОС', 'ОТГОВОР а)', 'ОТГОВОР б)'], ['Q1', 'a', 'b'], ['Q2', 'c', 'd']]))
    assert [q['question'] for q in qs] == ['Q1', 'Q2']


def test_xlsx_without_header_row_unchanged(tmp_path):
    qs = parse_xls_colors(_xlsx(tmp_path, [['Title only'], ['Q1', 'a', 'b'], ['Q2', 'c', 'd']]))
    assert [q['question'] for q in qs] == ['Q1', 'Q2']


def test_xls_fixture_unchanged():
    assert [q['question'] for q in parse_xls_colors(FIXTURE)][0] == 'Plain question'
