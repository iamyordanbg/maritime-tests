"""PDF с картинки, разбити на дребни парчета / нарисувани като чертежи (етикети за опасност): „графичен режим“ — една снимка на място."""
import io
import os
import tempfile

from PIL import Image

from app.services.pdf_import import parse_pdf
from tests.unit.pdf_fixture import HEADER, ROW_H, TOP, X_EDGES, make_pdf, question


def _cell_origin(row, col):
    """Горен ляв ъгъл на клетка в координати на PDF (y нагоре): (x, y_top)."""
    return X_EDGES[col], TOP - row * ROW_H


def _tiles(row, col, count):
    """`count` дребни картинки (2x2 pt, по-малки от 3 pt) една до друга вътре в клетката (по ред на HEADER: 3 реда заглавие)."""
    x0, y_top = _cell_origin(row, col)
    ops = []
    for i in range(count):
        x, y = x0 + 8 + (i % 10) * 2, y_top - 10 - (i // 10) * 2
        ops.append(f'q 2 0 0 2 {x} {y} cm /Im1 Do Q')
    return ops


def _rect(row, col, rgb='1 0 0'):
    x0, y_top = _cell_origin(row, col)
    return [f'{rgb} rg {x0 + 10} {y_top - 24} 18 14 re f', '0 g']


def _parse(rows, ops):
    fd, path = tempfile.mkstemp(suffix='.pdf'); os.close(fd)
    open(path, 'wb').write(make_pdf([*HEADER, *rows], extra_ops=ops))
    try:
        return parse_pdf(path)
    finally:
        os.remove(path)


ROWS = [question(1, 'First', ['a1', 'a2', 'a3', 'a4'], 'a'), question(2, 'Second', ['b1', 'b2', 'b3', 'b4'], 'b')]
FIRST_ROW = len(HEADER)         # индекс на реда на първия въпрос в таблицата


def _png(data):
    return Image.open(io.BytesIO(data)).convert('RGB')


def test_fragmented_picture_becomes_one_picture_in_its_cell():
    ops = _tiles(FIRST_ROW + 1, 3, 60)                       # 60 парчета в клетката „отговор b“ на втория въпрос
    qs = _parse(ROWS, ops)
    assert qs.picture_stats == {'question': 0, 'answer': 1} and qs.pictures_in_file == 1       # едно място, не 60 парчета
    assert qs.merged_places == []
    q2 = qs[1]
    assert [o.get('has_image') for o in q2['options']] == [None, True, None, None]
    (_idx, (data, fmt)), = q2['_option_images']
    assert fmt == 'png' and any(px != (255, 255, 255) for px in _png(data).getdata())


def test_vector_drawing_is_cut_out_with_its_colour():
    qs = _parse(ROWS, _tiles(FIRST_ROW, 2, 60) + _rect(FIRST_ROW + 1, 4))      # едно парчово място + един чертеж
    assert qs.picture_stats == {'question': 0, 'answer': 2} and qs.pictures_in_file == 2
    drawing = dict(qs[1]['_option_images'])[2][0]               # отговор c на втория въпрос
    assert (255, 0, 0) in {px for px in _png(drawing).getdata()}


def test_plain_coloured_cell_is_not_a_picture():
    x0, y_top = _cell_origin(FIRST_ROW, 3)
    fill = [f'0 1 0 rg {x0 + 1} {y_top - ROW_H + 1} {X_EDGES[4] - x0 - 2} {ROW_H - 2} re f', '0 g']
    qs = _parse(ROWS, _tiles(FIRST_ROW + 1, 2, 60) + fill)      # има парчета (графичен режим) + запълнена клетка
    assert qs.pictures_in_file == 1


def test_drawing_outside_the_table_is_reported_as_unreadable():
    x = X_EDGES[0]
    outside = ['0 0 1 rg', f'{x + 20} {TOP + 12} 30 18 re f', '0 g']       # над таблицата
    qs = _parse(ROWS, _tiles(FIRST_ROW, 2, 60) + outside)
    assert qs.pictures_in_file == 2 and qs.picture_stats['answer'] == 1       # една прочетена + една нечетима


def test_few_small_pictures_do_not_switch_the_mode():
    qs = _parse(ROWS, _tiles(FIRST_ROW, 2, 5))                  # под прага: обикновен режим, всяка картинка е отделна
    assert qs.pictures_in_file == 5
