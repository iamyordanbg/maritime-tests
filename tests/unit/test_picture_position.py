"""Къде реално се вижда снимката и на кой въпрос е: пиксел-позиция (отстъп + височини на редовете) и блок на въпроса."""
from app.services.picture_position import RowAxis, located, place_pictures
from app.services.row_blocks import RowBlocks

H = 20                      # всеки ред е 20 px, освен ако не е зададено друго


def _axis(heights=None):
    heights = heights or {}
    return RowAxis(lambda r: heights.get(r, H))


def _pic(row, extent, col=0):
    return located((row, col, b'img'), extent)


def test_span_uses_offsets_and_row_heights():
    ax = _axis({2: 40})
    assert ax.top(1) == 0 and ax.top(2) == 20 and ax.top(3) == 60
    assert ax.span((2, 10, 3, 5, 'px')) == (30, 65)
    assert ax.span((1, 0.5, 1, 1.0, 'frac')) == (10, 20)
    assert ax.span((2, 10, None, 25, 'px')) == (30, 55)                 # ъгъл + височина
    assert ax.span((1, 500, 1, 500, 'px')) == (20, 21)                  # отстъпът е най-много до края на реда; няма нулева височина


def test_picture_anchored_on_one_question_but_lying_on_the_next_goes_to_the_next():
    # въпрос 1 = редове 2-3 (3 е продължение), въпрос 2 = редове 4-5; снимка закачена на ред 3 при отстъп 17 от 20 px, стига до ред 5
    ax, blocks = _axis(), RowBlocks({3: 2, 5: 4})
    pics = [_pic(3, (3, 17, 5, 10, 'px'))]
    assert place_pictures(pics, [2, 4], blocks, ax) == [(4, 0, b'img')]


def test_picture_that_lies_on_its_own_question_keeps_its_row():
    ax, blocks = _axis(), RowBlocks()
    assert place_pictures([_pic(2, (2, 2, 2, 15, 'px'))], [2, 3], blocks, ax) == [(2, 0, b'img')]
    # ред под въпроса (празен ред, част от неговия блок): остава на същия ред, т.е. „снимка на въпроса“, не на отговор
    assert place_pictures([_pic(3, (3, 2, 3, 15, 'px'), col=2)], [2, 5], blocks, ax) == [(3, 2, b'img')]


def test_continuation_row_goes_back_to_its_question():
    ax, blocks = _axis(), RowBlocks({3: 2})
    assert place_pictures([_pic(3, (3, 2, 3, 15, 'px'))], [2, 4], blocks, ax) == [(2, 0, b'img')]


def test_tall_picture_goes_to_the_block_it_covers_most():
    ax, blocks = _axis(), RowBlocks()
    # въпроси на редове 2, 3, 4; снимка от ред 2 (отстъп 18 от 20) до ред 4 (отстъп 20): повечето е върху въпрос 3
    assert place_pictures([_pic(2, (2, 18, 4, 20, 'px'))], [2, 3, 4], blocks, ax) == [(3, 0, b'img')]


def test_unknown_position_or_picture_above_all_questions_keeps_its_row():
    ax, blocks = _axis(), RowBlocks({4: 3})
    assert place_pictures([located((4, 0, b'x'), None)], [3, 6], blocks, ax) == [(3, 0, b'x')]       # продължението -> към въпроса
    assert place_pictures([_pic(1, (1, 0, 1, 10, 'px'))], [3, 6], blocks, ax) == [(1, 0, b'img')]     # над първия въпрос
    assert place_pictures([(7, 1, b'plain')], [3, 6], blocks, ax) == [(7, 1, b'plain')]               # обикновен кортеж без позиция


def test_extra_fields_of_the_picture_are_kept():
    ax = _axis()
    out = place_pictures([located((2, 3, b'd', 'png'), (2, 0, 2, 10, 'px'))], [2], RowBlocks(), ax)
    assert out == [(2, 3, b'd', 'png')]
