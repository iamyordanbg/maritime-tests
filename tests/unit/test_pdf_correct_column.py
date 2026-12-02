"""PDF: колоната „Correct answer“ не е отговор; удебеленото е верен; сверяване с колоната; заглавните редове не са въпроси."""
import os
import tempfile

import pytest

from app.routes.admin_tests_mgmt import parse_xls_colors
from app.services.pdf_correct_column import answer_index, find_header, reconcile
from tests.unit.pdf_fixture import CATEGORY_HEADER, HEADER, category_question, make_pdf, question

A = ['first', 'second', 'third', 'fourth']


def _parse(rows, images=()):
    fd, path = tempfile.mkstemp(suffix='.pdf'); os.close(fd)
    with open(path, 'wb') as f:
        f.write(make_pdf(rows, images))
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
    assert find_header(rows) == (3, 4, 1)                                     # включва реда „1 2 3 …“
    assert find_header(rows[:3]) == (2, 4, 1)
    assert find_header([['№', 'Question', 'answer (a)', 'answer (b)']]) == (0, None, 1)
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


def test_find_header_with_a_category_column_before_the_question():
    bg = [['№', 'КОМПЕТЕНТНОСТ', 'ВЪПРОС', 'ОТГОВОР а)', 'ОТГОВОР б)', 'ОТГОВОР в)', 'ОТГОВОР г)']]
    assert find_header(bg) == (0, None, 2)
    assert find_header([['', 'ВЪПРОС', 'ОТГОВОР а)']]) == (0, None, 1)
    assert find_header([['№', 'КОМПЕТЕНТНОСТ', 'ВЪПРОС']]) is None            # няма колона с отговори след въпроса


def test_category_column_is_not_the_question_nor_an_answer_and_pictures_go_to_the_question():
    rows = CATEGORY_HEADER + [category_question(1, 'Mechanics', 'Q one', A, (None, 'bold', None, None)),
                              category_question(2, '', 'Q two', A, (None, None, None, 'bold')),
                              category_question(3, '', 'Q three', A, ('bold', None, None, None))]
    qs = _parse(rows, images=[(3, 2), (4, 2)])                             # снимка в колоната на въпроса на въпроси 2 и 3
    assert [q['question'] for q in qs] == ['Q one', 'Q two', 'Q three']
    assert [[o['text'] for o in q['options']] for q in qs] == [A, A, A]
    assert _correct(qs) == [['b'], ['d'], ['a']] and qs.skipped_count == 0 and qs.no_correct == []
    assert qs.pictures_in_file == 2 and qs.picture_stats == {'question': 2, 'answer': 0}
    assert [bool(q.get('_image_data') or q.get('has_image')) for q in qs] == [False, True, True]


def test_a_row_with_only_a_number_is_an_empty_row_not_an_error():
    rows = HEADER + [question(1, 'Q one', A, '', ('bold', None, None, None)),
                     ['2', '', '', '', '', '', ''],                           # само номер: празен ред
                     question(3, 'Q three', A, '', (None, 'bold', None, None))]
    qs = _parse(rows)
    assert [q['question'] for q in qs] == ['Q one', 'Q three']
    assert qs.skipped_count == 0 and qs.no_correct == []                      # нито „пропуснат ред“, нито „без верен отговор“


def test_a_row_with_answers_but_no_question_is_still_reported_nothing_is_guessed():
    rows = HEADER + [question(1, 'Q one', A, '', ('bold', None, None, None)),
                     ['2', '', 'x1', 'x2', 'x3', 'x4', ''],                   # има отговори, няма въпрос
                     question(3, 'Q three', A, '', (None, 'bold', None, None))]
    qs = _parse(rows)
    assert [q['question'] for q in qs] == ['Q one', 'Q three'] and qs.skipped_count == 1
