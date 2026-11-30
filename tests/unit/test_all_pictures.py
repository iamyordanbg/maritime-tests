"""Нито една снимка от файла не се губи: няколко снимки на едно място се слепват, снимки в колона на отговор са на отговора."""
import io

import openpyxl
from openpyxl.drawing.image import Image as XImg
from openpyxl.styles import Font
from PIL import Image

from app.routes.admin_tests_mgmt import parse_xls_colors
from app.services.test_import_images import attach_pictures, merge_pictures, unreadable_pictures


def _png(color, size=(40, 30)):
    buf = io.BytesIO(); Image.new('RGB', size, color).save(buf, 'PNG'); return buf.getvalue()


def _x(color, size=(40, 30)):
    return XImg(io.BytesIO(_png(color, size)))


def test_merge_stacks_different_pictures_lossless_and_dedupes_identical_ones():
    a, b = _png('red', (40, 30)), _png('blue', (60, 20))
    data, fmt = merge_pictures([a, b])
    im = Image.open(io.BytesIO(data))
    assert fmt == 'png' and im.size == (60, 30 + 8 + 20)
    assert im.getpixel((30, 5)) == (255, 0, 0) and im.getpixel((30, 45)) == (0, 0, 255)      # цветовете са непроменени
    assert merge_pictures([a, a, a]) == (a, 'png')                                            # еднакви = една, байт по байт


def test_attach_puts_every_picture_somewhere_and_reports_counts():
    qs = [{'id': 1, 'options': [{'_ai': 0}, {'_ai': 1}]}, {'id': 2, 'options': [{'_ai': 0}]}]
    pics = [(2, 0, _png('red')), (2, 2, _png('blue')), (3, 1, _png('green')), (3, 5, _png('red', (9, 9))), (5, 0, _png('red', (7, 7)))]
    stats = attach_pictures(qs, [2, 5], pics, answer_cols=[2, 3], option_key='_ai')
    # ред 2: снимка на въпрос 1 + снимка на отговор 0 (колона 2); ред 3 (без въпрос): още две на въпрос 1; ред 5: на въпрос 2
    assert stats == {'question': 4, 'answer': 1}
    assert qs[0]['has_image'] and qs[1]['has_image']
    assert Image.open(io.BytesIO(qs[0]['_image_data'][0])).height > 30                         # три слепени снимки: по-високи от една
    assert qs[0]['options'][0]['has_image'] and len(qs[0]['_option_images']) == 1


def test_unreadable_counts_what_is_in_file_but_not_attached():
    from app.services.test_import_images import ParsedQuestions
    q = ParsedQuestions(); q.pictures_in_file, q.picture_stats = 10, {'question': 6, 'answer': 2}
    assert unreadable_pictures(q) == 2
    q.picture_stats = None
    assert unreadable_pictures(q) is None


def test_old_format_xlsx_keeps_all_pictures_including_answer_pictures(tmp_path):
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['NO', 'QUESTION', 'ANSWER_1', 'ANSWER_2', 'ANSWER_3', 'CORRECT_ANSWER'])
    ws.append([1, 'Q with two pictures', 'a', 'b', 'c', 2])
    ws.append([2, 'Q with answer pictures', None, None, 'c', 1])
    for cell, color in (('B2', 'red'), ('F2', 'blue'), ('C3', 'green'), ('D3', 'yellow')):
        img = _x(color); img.anchor = cell; ws.add_image(img)
    path = tmp_path / 'old.xlsx'; wb.save(path)
    qs = parse_xls_colors(str(path))
    assert len(qs) == 2
    assert qs[0]['has_image'] and Image.open(io.BytesIO(qs[0]['_image_data'][0])).height > 30       # две снимки на въпрос 1, слепени
    assert [o.get('has_image') for o in qs[1]['options']] == [True, True, None] or sum(1 for o in qs[1]['options'] if o.get('has_image')) == 2
    assert qs.picture_stats['question'] + qs.picture_stats['answer'] == 4
    assert unreadable_pictures(qs) == 0
