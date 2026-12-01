"""PDF: колоната „Correct answer“ не е отговор; удебеленото е верен; сверяване с колоната; заглавните редове не са въпроси."""
import os
import tempfile

import pytest

from app.routes.admin_tests_mgmt import parse_xls_colors
from app.services.pdf_correct_column import answer_index, find_header, reconcile
from tests.unit.pdf_fixture import HEADER, make_pdf, question

A = ['first', 'second', 'third', 'fourth']


def _parse(rows):
    fd, path = tempfile.mkstemp(suffix='.pdf'); os.close(fd)
    with open(path, 'wb') as f:
        f.write(make_pdf(rows))
    try:
        return parse_xls_colors(path)
    finally:
        os.remove(path)


def _correct(qs):
    return [[o['letter'] for o in q['options'] if o['isCorrect']] for q in qs]


def test_answer_index_reads_numbers_and_letters():
    assert [answer_index(v) for v in ('1', '3', '3.', ' 4) ', 'в', 'В', 'c', 'D')] == [0, 2, 2, 3, 2, 2, 2, 3]
    assert all(answer_index(v) is None for v in ('', None, '0', 'xx', 'ж', '3 4'))


def test_find_header_returns_last_header_row_and_correct_column():
    rows = [['', 'FUNCTION', 'X'], ['LEVEL', '', 'OP'], ['№', 'Question', 'answer (a)', 'answer (b)', 'Correct\nanswer'], ['1', '2', '3', '4', '5']]
    assert find_header(rows) == (3, 4)                                       # включва реда „1 2 3 …“
    assert find_header(rows[:3]) == (2, 4)
    assert find_header([['№', 'Question', 'answer (a)', 'answer (b)']]) == (0, None)
    assert find_header([['1', 'What is it', 'a', 'b'], ['2', 'And', 'c', 'd']]) is None     # няма заглавие -> нищо не се пропуска


def _opts(*marked):
    return [{'letter': 'abcd'[i], 'isCorrect': i in marked, '_ai': i} for i in range(4)]


def test_reconcile_fills_agrees_or_reports_conflict():
    o = _opts(); assert reconcile(o, '3', 1, 5) is None and [x['isCorrect'] for x in o] == [False, False, True, False]   # нищо отбелязано -> колоната
    o = _opts(2); assert reconcile(o, '3', 1, 5) is None and [x['isCorrect'] for x in o] == [False, False, True, False]  # съвпада
    o = _opts(0); c = reconcile(o, '3', 7, 9)
    assert c == {'id': 7, 'row': 9, 'marked': ['a'], 'column': 'c'} and [x['isCorrect'] for x in o] == [True, False, False, False]  # остава отбелязаното
    o = _opts(0, 2); assert reconcile(o, '3', 1, 1)['marked'] == ['a', 'c']                                          # две отбелязани, една в колоната
    o = _opts(1); assert reconcile(o, '', 1, 1) is None and reconcile(o, 'zz', 1, 1) is None                         # празна/непонятна колона
    o = _opts(1); assert reconcile(o[:2], '4', 1, 1) is None                                                         # сочи липсващ отговор


def test_header_rows_and_correct_column_are_not_questions_or_answers():
    qs = _parse(HEADER + [question(1, 'Q one', A, '2', ('bold', None, None, None))])
    assert len(qs) == 1 and qs[0]['question'] == 'Q one'
    assert [o['text'] for o in qs[0]['options']] == A                        # „2“ от колоната не е 5-и отговор
    assert qs.skipped_count == 0


def test_bold_answer_is_the_correct_one():
    qs = _parse(HEADER + [question(1, 'Q one', A, '', (None, None, 'bold', None)), question(2, 'Q two', A, '', ('bold', None, None, None))])
    assert _correct(qs) == [['c'], ['a']] and qs.conflicts == [] and qs.no_correct == []


def test_all_bold_is_not_a_marking_and_colour_beats_bold():
    qs = _parse(HEADER + [question(1, 'all bold', A, '', ('bold',) * 4),
                          question(2, 'colour wins', A, '', ('bold', 'blue', None, None))])
    assert _correct(qs) == [[], ['b']] and [x['id'] for x in qs.no_correct] == [1]


def test_column_fills_when_text_has_no_marking_and_agrees_otherwise():
    qs = _parse(HEADER + [question(1, 'column only', A, '3'), question(2, 'agree', A, '2', ('blue-bold', None, None, None)),
                          question(3, 'agree', A, '2', (None, 'blue', None, None))])
    assert _correct(qs)[0] == ['c'] and _correct(qs)[2] == ['b']
    assert [c['id'] for c in qs.conflicts] == [2]


def test_disagreement_keeps_the_marked_answer_and_is_reported_with_both_letters():
    qs = _parse(HEADER + [question(1, 'ok', A, '1', ('bold', None, None, None)), question(2, 'differs', A, '3', ('bold', None, None, None))])
    assert _correct(qs) == [['a'], ['a']]
    assert len(qs.conflicts) == 1 and qs.conflicts[0]['id'] == 2 and qs.conflicts[0]['marked'] == ['a'] and qs.conflicts[0]['column'] == 'c'
    assert qs.conflicts[0]['row'] == 5                                       # ред във файла: 3 заглавни реда + 2-ри въпрос = ред 5


def test_pdf_without_header_and_without_column_behaves_as_before():
    rows = [['1', 'Q one', ('first', 'blue'), 'second', 'third', 'fourth', ''], ['2', 'Q two', 'a', 'b', ('c', 'blue'), 'd', '']]
    qs = _parse(rows)
    assert len(qs) == 2 and _correct(qs) == [['a'], ['c']] and qs.conflicts == []
    assert [len(q['options']) for q in qs] == [4, 4]                         # празната 7-а клетка не е отговор
