"""Плаващи текстови кутийки (формули) над отговорите: четат се от .xls и .xlsx във всички формати и не се губят."""
import os

from app.routes.admin_tests_mgmt import parse_xls_colors
from app.services.sheet_import import totals
from app.services.test_import_images import unread_text_boxes
from app.services.text_boxes import attach_text_boxes, clean_text, xls_text_boxes, xlsx_text_boxes
from app.services.upload_preview import count_import

FX = os.path.join(os.path.dirname(__file__), '..', 'fixtures')
OLD_XLS, OLD_XLSX, NEW_XLSX = (os.path.join(FX, n) for n in ('text_boxes_old.xls', 'text_boxes_old.xlsx', 'text_boxes_image_layout.xlsx'))


def test_clean_text_symbol_font_math_letters_and_spaces():
    assert clean_text('λ=GM sin') == 'λ=GM sinθ'
    assert clean_text('\U0001D434 = \U0001D435') == 'A = B'            # математически букви -> обикновени
    assert clean_text('  a \r b\x00 ') == 'a b'
    assert clean_text('Привет ±') == 'Привет ±'                          # другите знаци не се пипат


def test_readers_return_row_col_text():
    for rows in (xls_text_boxes(OLD_XLS), xlsx_text_boxes(OLD_XLSX)):
        assert [(r, c, t) for r, c, t in rows] == [(2, 3, 'x = y + 1'), (3, 2, 'z = 2')]


def test_old_layout_xls_and_xlsx_box_becomes_answer_even_when_cell_empty():
    for f in (OLD_XLS, OLD_XLSX):
        qs = parse_xls_colors(f)
        assert [o['text'] for o in qs[0]['options']] == ['plain a', 'by', 'x = y + 1']
        assert [o['text'] for o in qs[1]['options']] == ['first', 'z = 2']
        assert qs.text_box_stats == {'question': 0, 'answer': 2} and qs.text_boxes_in_file == 2
        assert unread_text_boxes(qs) == 0 and [o['isCorrect'] for o in qs[0]['options']] == [True, False, False]


def test_image_layout_box_becomes_answer():
    qs = parse_xls_colors(NEW_XLSX)
    assert [o['text'] for o in qs[0]['options']] == ['plain a', 'by', 'x = y + 1']
    assert qs.text_box_stats == {'question': 0, 'answer': 1} and unread_text_boxes(qs) == 0


def test_box_text_is_appended_to_existing_cell_text():
    qs = [{'question': 'Q', 'options': [{'text': 'formula', '_ai': 0}, {'text': 'other', '_ai': 1}]}]
    stats = attach_text_boxes(qs, [5], [(5, 1, 'a = b')], [1, 2], '_ai')
    assert qs[0]['options'][0]['text'] == 'formula a = b' and stats == {'question': 0, 'answer': 1}


def test_box_outside_answer_columns_goes_to_question_and_lone_box_is_counted_unread():
    qs = [{'question': 'Q1', 'options': [{'text': 'a', '_ai': 0}]}, {'question': 'Q2', 'options': [{'text': 'b', '_ai': 0}]}]
    stats = attach_text_boxes(qs, [3, 10], [(1, 1, 'before any question'), (4, 5, 'F = m a'), (11, 1, 'skipped row')],
                              [1], '_ai', skip_rows={11})
    assert qs[0]['question'] == 'Q1 F = m a' and qs[1]['question'] == 'Q2'
    assert stats == {'question': 1, 'answer': 0}                          # другите две не са прикачени (нищо не се измисля)


def test_preview_counts_and_totals_include_text_boxes():
    counts = count_import(parse_xls_colors(OLD_XLS))
    assert (counts['text_boxes_in_file'], counts['text_boxes_in_answers'], counts['text_boxes_unread']) == (2, 2, 0)
    assert counts['pictures_total'] == 0                                  # кутийките не са снимки
    assert totals([dict(counts, questions=2)])['text_boxes_in_answers'] == 2


def test_file_without_boxes_is_unchanged():
    qs = parse_xls_colors(os.path.join(FX, 'old_format_bold.xls'))
    assert qs.text_boxes_in_file == 0 and qs.text_box_stats == {'question': 0, 'answer': 0}
