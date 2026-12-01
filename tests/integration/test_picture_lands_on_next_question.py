"""Снимка, закачена на реда на един въпрос, но реално лежаща върху следващия (F-3_BG): отива при следващия въпрос."""
import io
import os
import tempfile

import openpyxl
from openpyxl.drawing.image import Image as XlImage
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, TwoCellAnchor
from openpyxl.styles import Font
from PIL import Image

from app.routes.admin_tests_mgmt import parse_xls_colors

BLUE = Font(color='FF0000FF')
EMU = 9525


def _png(color):
    buf = io.BytesIO(); Image.new('RGB', (8, 8), color).save(buf, 'PNG'); buf.seek(0)
    return XlImage(buf)


def _place(ws, color, row0, off_px, to_row0, to_off_px):
    img = _png(color)
    img.anchor = TwoCellAnchor(editAs='oneCell', _from=AnchorMarker(col=0, row=row0, colOff=0, rowOff=off_px * EMU),
                               to=AnchorMarker(col=1, row=to_row0, colOff=0, rowOff=to_off_px * EMU))
    ws.add_image(img)


def _book():
    """Ред 1 заглавие; въпрос А = редове 2-3 (слети отговори), въпрос Б = редове 4-5, въпрос В = ред 6."""
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['Question', 'A', 'B', 'C', 'D'])
    ws.append(['Flag A', 'a1', 'a2', 'a3', 'a4']); ws['B2'].font = BLUE
    ws.append(['means'])
    ws.append(['Flag B', 'b1', 'b2', 'b3', 'b4']); ws['C4'].font = BLUE
    ws.append(['means'])
    ws.append(['Question C', 'c1', 'c2', 'c3', 'c4']); ws['D6'].font = BLUE
    for col in 'BCDE':
        ws.merge_cells(f'{col}2:{col}3'); ws.merge_cells(f'{col}4:{col}5')
    for r, pt in {1: 15, 2: 60, 3: 16, 4: 29, 5: 16, 6: 40}.items():
        ws.row_dimensions[r].height = pt
    return wb


def _parse(wb):
    fd, path = tempfile.mkstemp(suffix='.xlsx'); os.close(fd)
    wb.save(path)
    try:
        return parse_xls_colors(path)
    finally:
        os.remove(path)


def _raw(q):
    return q.get('_image_data')[0] if q.get('_image_data') else None


def test_picture_anchored_on_the_continuation_row_but_lying_on_the_next_question_goes_to_the_next():
    wb = _book(); ws = wb.active
    _place(ws, (250, 220, 0), 1, 20, 2, 5)                  # жълт: върху въпрос А (ред 2, цял)
    _place(ws, (200, 0, 0), 2, 15, 4, 17)                   # червен: закачен на ред 3 (продължение на А), отстъп 15 от 21 px, но лежи върху Б
    qs = _parse(wb)
    assert [q['question'] for q in qs] == ['Flag A means', 'Flag B means', 'Question C']
    assert qs[0].get('has_image') and qs[1].get('has_image') and not qs[2].get('has_image')
    assert _raw(qs[0]) != _raw(qs[1])                       # всяка снимка е на своя въпрос, не са слепени в една
    assert qs.picture_stats == {'question': 2, 'answer': 0}


def test_both_pictures_stay_together_when_both_lie_on_the_same_question():
    wb = _book(); ws = wb.active
    _place(ws, (250, 220, 0), 1, 20, 1, 50)
    _place(ws, (200, 0, 0), 2, 1, 2, 12)
    qs = _parse(wb)
    assert qs[0].get('has_image') and not qs[1].get('has_image')           # и двете са на А -> слепват се в една (както досега)
    assert qs.picture_stats == {'question': 2, 'answer': 0}
