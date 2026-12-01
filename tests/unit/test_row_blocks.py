"""Двуредови въпроси: чисти правила (слети клетки / рамка) и проверката за по-малко отговори от обичайното."""
from app.services.question_review import few_answers, usual_answer_count
from app.services.row_blocks import RowBlocks, find_continuations, join_text


def _find(rows, merged=None, lines=(), framed=True, first=1):
    """rows: {ред: (има_въпрос, има_отговор)}; merged: {ред: най-горен ред на сливането}; lines: редове с линия над тях."""
    merged = merged or {}
    return find_continuations(first, max(rows), lambda r: rows[r][0], lambda r: rows[r][1],
                              lambda r: merged.get(r), lambda r: r in lines, lambda r: framed)


def test_merged_answers_make_the_next_row_a_continuation():
    rows = {1: (True, True), 2: (True, False), 3: (True, True), 4: (True, False)}
    assert _find(rows, merged={2: 1, 4: 3}) == {2: 1, 4: 3}


def test_merge_that_starts_before_the_block_is_ignored():
    rows = {1: (True, True), 2: (True, True), 3: (True, False)}
    assert _find(rows, merged={3: 1}, framed=False) == {}          # сливането започва в друг въпрос


def test_frame_rule_needs_no_answers_no_line_and_a_framed_table():
    rows = {1: (True, True), 2: (True, False), 3: (True, True)}
    assert _find(rows) == {2: 1}                                  # без линия между 1 и 2
    assert _find(rows, lines={2}) == {}                           # има линия -> отделен въпрос
    assert _find(rows, framed=False) == {}                        # таблица без рамка -> старото поведение
    rows[2] = (True, True)
    assert _find(rows) == {}                                      # редът има отговори -> не е продължение


def test_empty_question_row_breaks_the_block():
    rows = {1: (True, True), 2: (False, False), 3: (True, False)}
    assert _find(rows, merged={3: 1}) == {}


def test_three_row_question_chains_to_the_same_base():
    rows = {1: (True, True), 2: (True, False), 3: (True, False)}
    assert _find(rows, merged={2: 1, 3: 1}) == {2: 1, 3: 1}
    b = RowBlocks({2: 1, 3: 1})
    assert b.rows_of(1) == [1, 2, 3] and b.base_of(3) == 1 and b.base_of(7) == 7
    assert b.remap([(3, 0, 'x'), (9, 1, 'y')]) == [(1, 0, 'x'), (9, 1, 'y')]


def test_join_text_strips_parts_and_skips_empty_ones():
    assert join_text(['Flag  ', None, '', '   means ']) == 'Flag means'
    assert join_text(['a  b']) == 'a  b'                          # вътрешните интервали не се пипат


def _qs(counts):
    return [{'id': i + 1, 'options': [{}] * n} for i, n in enumerate(counts)]


def test_usual_count_is_the_most_common_not_a_fixed_number():
    assert usual_answer_count(_qs([4, 4, 4, 2])) == 4
    assert usual_answer_count(_qs([3, 3, 3, 4])) == 3
    assert usual_answer_count(_qs([3, 4])) == 4                   # при равенство — по-големият
    assert usual_answer_count(_qs([0, 0])) is None


def test_few_answers_lists_short_and_empty_questions_with_their_rows():
    qs = _qs([3, 3, 2, 3, 0])
    assert few_answers(qs, [2, 3, 4, 5, 6], extra_rows=[9]) == [
        {'id': 3, 'row': 4, 'count': 2, 'usual': 3}, {'id': 5, 'row': 6, 'count': 0, 'usual': 3},
        {'id': None, 'row': 9, 'count': 0, 'usual': 3}]
    assert few_answers(_qs([4, 4]), [2, 3]) == []
