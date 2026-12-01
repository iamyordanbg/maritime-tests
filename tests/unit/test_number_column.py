"""Колона A с номера на въпросите (без заглавие): чисти правила за разпознаване."""
from app.services.number_column import is_number, numbered_layout


def _rows(*rows):
    return [list(r) for r in rows]


def test_is_number_accepts_numbers_with_dot_or_bracket_only():
    assert all(is_number(v) for v in (52, 52.0, '52', '52.', ' 46. ', '7)'))
    assert not any(is_number(v) for v in (None, '', True, 'Signal flag', '52 hours', 52.5, -1, '12345'))


def test_numbered_file_without_header_starts_at_row_one():
    rows = _rows((46.0, 'Q1', 'a', 'b', 'c', 'd'), ('48.', 'Q2', 'a', 'b', 'c', 'd'), (None, 'Signal flag', 'a', 'b', 'c', 'd'),
                 (50, 'Q3', 'a', 'b', 'c', 'd'))
    assert numbered_layout(rows, 6, 1) == (0, 1, [2, 3, 4, 5])


def test_title_row_with_words_is_kept_as_title():
    rows = _rows(('No', 'Question', 'a', 'b', 'c'), (1, 'Q1', 'a', 'b', 'c'), (2, 'Q2', 'a', 'b', 'c'), (3, 'Q3', 'a', 'b', 'c'))
    assert numbered_layout(rows, 5, 1) == (1, 1, [2, 3, 4])


def test_old_format_is_not_touched():
    old = _rows(('Question text 1', 'a', 'b', 'c', 'd'), ('Question text 2', 'a', 'b', 'c', 'd'), ('Question text 3', 'a', 'b', 'c', 'd'))
    assert numbered_layout(old, 5, 1) is None
    mixed = _rows((1, 'Q1', 'a', 'b'), (2, 'Q2', 'a', 'b'), (3, 'Q3', 'a', 'b'), ('Text in A', 'x', 'a', 'b'))
    assert numbered_layout(mixed, 4, 1) is None                       # текст в A на ред с данни = стар формат


def test_too_few_numbers_or_no_text_in_b_or_too_few_columns():
    assert numbered_layout(_rows((1, 'Q', 'a', 'b'), (2, 'Q', 'a', 'b')), 4, 1) is None            # само 2 номера
    numeric_table = _rows((1, 10, 5, 6), (2, 11, 5, 6), (3, 12, 5, 6))
    assert numbered_layout(numeric_table, 4, 1) is None                                              # В е число, не въпрос
    assert numbered_layout(_rows((1, 'Q', 'a'), (2, 'Q', 'a'), (3, 'Q', 'a')), 3, 1) is None         # няма 2 отговора
    assert numbered_layout([], 5, 1) is None
