"""PDF като „ADN“: колона 1 = въпрос (БЕЗ колона с номер), А–Г, „Верен отговор“ с буква; горната рамка на заглавния ред е 2 pt."""
import os
import tempfile

from app.services.pdf_import import parse_pdf
from tests.unit.pdf_fixture import make_pdf

EDGES = [20, 300, 420, 540, 660, 740, 800]            # 6 колони: въпрос, a, b, c, d, верен отговор
HEAD = ['Question', 'Answer A', 'Answer B', 'Answer C', 'Answer D', 'Correct answer']


def _row(text, letter, styles=(None,) * 4):
    answers = [(f'{text} ans {c}', s) if s else f'{text} ans {c}' for c, s in zip('abcd', styles)]
    return [text, *answers, letter]


def _parse(rows, thick=(0, 1)):
    fd, path = tempfile.mkstemp(suffix='.pdf'); os.close(fd)
    open(path, 'wb').write(make_pdf([HEAD, *rows], edges=EDGES, thick_lines=thick))
    try:
        return parse_pdf(path)
    finally:
        os.remove(path)


def _correct(q):
    return [o['letter'] for o in q['options'] if o['isCorrect']]


def test_header_without_number_column_and_thick_header_lines_keep_every_question():
    qs = _parse([_row('Q one', 'b'), _row('Q two', 'a'), _row('Q three', 'd')])
    assert [q['question'] for q in qs] == ['Q one', 'Q two', 'Q three']             # първият въпрос (под дебелата линия) не се губи
    assert [_correct(q) for q in qs] == [['b'], ['a'], ['d']]
    assert [len(q['options']) for q in qs] == [4, 4, 4]
    assert all('Answer' not in o['text'] and o['text'] not in ('a', 'b', 'c', 'd') for q in qs for o in q['options'])   # буквата не е отговор
    assert qs.no_correct == [] and qs.conflicts == [] and qs.skipped_count == 0


def test_marked_answer_differing_from_letter_is_flagged_and_kept():
    qs = _parse([_row('Q one', 'b', ('bold', None, None, None)), _row('Q two', 'c')])
    assert _correct(qs[0]) == ['a'] and qs[0]['conflict'] == {'marked': ['a'], 'column': 'b'}
    assert _correct(qs[1]) == ['c'] and 'conflict' not in qs[1]


def test_row_with_letter_but_no_question_is_counted_not_dropped_silently():
    qs = _parse([_row('Q one', 'b'), ['', 'x', 'y', 'z', 'w', 'a']])
    assert len(qs) == 1 and qs.skipped_count == 1


def test_letter_only_row_is_counted():
    qs = _parse([_row('Q one', 'b'), ['', '', '', '', '', 'c']])
    assert len(qs) == 1 and qs.skipped_count == 1


def test_file_with_number_column_is_read_as_before():
    from tests.unit.pdf_fixture import HEADER, question
    fd, path = tempfile.mkstemp(suffix='.pdf'); os.close(fd)
    open(path, 'wb').write(make_pdf([*HEADER, question(1, 'Q', ['a', 'b', 'c', 'd'], 'c')]))
    try:
        qs = parse_pdf(path)
    finally:
        os.remove(path)
    assert len(qs) == 1 and _correct(qs[0]) == ['c']
