"""Файл с колона ИЗОБРАЖЕНИЕ пред въпроса: снимки към въпроса/отговорите, верен = удебелен; старият формат е непроменен."""
import io
import openpyxl
from openpyxl.drawing.image import Image as XImg
from openpyxl.styles import Font
from PIL import Image
from app.routes.admin_tests_mgmt import parse_xls_colors
from app.services.test_import_images import detect_layout

BOLD = Font(bold=True)


def _png(color, size=(40, 30)):
    buf = io.BytesIO(); Image.new('RGB', size, color).save(buf, 'PNG'); buf.seek(0)
    return XImg(buf)


def _put(ws, img, cell):
    img.anchor = cell; ws.add_image(img)


def _new_layout(tmp_path):
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['ИЗОБРАЖЕНИЕ', 'QUESTION', 'ANSWER_1', 'ANSWER_2', 'ANSWER_3', 'ANSWER_4', 'CORRECT_ANSWER'])
    ws.append([None, 'Q1 text', 'a1', 'b1', 'c1', 'd1', 'в'])                       # ред 2: без снимка
    ws.append([None, 'Q2 with picture', 'a2', 'b2', 'c2', 'd2', 'а'])               # ред 3: снимка на въпроса
    ws.append([None, 'Q3 picture answers', 'Фигура', 'Фигура', 'Фигура', 'Фигура', 'г'])   # ред 4
    ws.append([None, 'Q4 no correct', 'a4', 'b4', 'c4', 'd4', None])                # ред 5: няма удебелен
    ws['E2'].font = BOLD; ws['C3'].font = BOLD; ws['F4'].font = BOLD
    _put(ws, _png('red'), 'A3')                                                      # снимка на въпрос 2
    _put(ws, _png('red', (60, 40)), 'A4')                                            # снимка на въпрос 3
    for col, color in zip('CDEF', ('green', 'blue', 'yellow', 'black')):
        _put(ws, _png(color), f'{col}4')                                             # снимки-отговори на въпрос 3
    p = tmp_path / 'new.xlsx'; wb.save(p)
    return str(p)


def test_new_layout_detected_old_not(tmp_path):
    assert detect_layout(openpyxl.load_workbook(_new_layout(tmp_path)).active)
    wb = openpyxl.Workbook(); wb.active.append(['ВЪПРОС', 'ОТГОВОР а)', 'ОТГОВОР б)'])
    assert detect_layout(wb.active) is None


def test_new_layout_questions_bold_and_images(tmp_path):
    qs = parse_xls_colors(_new_layout(tmp_path))
    assert [q['question'] for q in qs] == ['Q1 text', 'Q2 with picture', 'Q3 picture answers', 'Q4 no correct']   # Q4 се качва без верен
    assert [n['id'] for n in qs.no_correct] == [4]                                                    # и се отбелязва за ръчно избиране
    assert [[o['text'] for o in q['options']] for q in qs][:2] == [['a1', 'b1', 'c1', 'd1'], ['a2', 'b2', 'c2', 'd2']]
    assert [[o['isCorrect'] for o in q['options']] for q in qs] == [
        [False, False, True, False], [True, False, False, False], [False, False, False, True], [False] * 4]
    assert [o['letter'] for o in qs[0]['options']] == ['a', 'b', 'c', 'd']                         # колоната CORRECT_ANSWER не е отговор
    assert not qs[0].get('has_image')
    assert qs[1]['has_image'] and qs[1]['_image_data'][1] == 'png'
    q3 = qs[2]
    assert [o['text'] for o in q3['options']] == ['Фигура', 'Фигура', 'Фигура', 'Фигура']          # текстът не се пипа
    assert [o.get('has_image') for o in q3['options']] == [True, True, True, True]
    assert [i for i, _ in q3['_option_images']] == [0, 1, 2, 3]
    assert q3['has_image'] and q3['_image_data'][1] == 'png'                                          # снимката на въпроса е отделно
    assert not qs[1]['options'][0].get('has_image') and '_option_images' not in qs[1]


def test_collect_images_flat_list_and_clean_questions(tmp_path):
    from app.services.test_import_images import collect_images
    from app.utils.images import option_image_id
    qs = parse_xls_colors(_new_layout(tmp_path))
    items = collect_images(qs)
    ids = [i for i, _ in items]
    assert ids == [2, 3] + [option_image_id(3, k) for k in range(4)]                                  # Q2 снимка, Q3 снимка + 4 отговора
    assert all('_image_data' not in q and '_option_images' not in q for q in qs)
    import json
    json.dumps(qs)                                                                                    # без bytes - може да се запише като JSON


def test_old_layout_unchanged(tmp_path):
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['ВЪПРОС', 'ОТГОВОР а)', 'ОТГОВОР б)', 'ОТГОВОР в)'])
    ws.append(['Old Q', 'x', 'y', 'z'])
    ws['C2'].font = Font(color='FF0000FF')
    p = tmp_path / 'old.xlsx'; wb.save(p)
    qs = parse_xls_colors(str(p))
    assert len(qs) == 1 and qs[0]['question'] == 'Old Q'
    assert [o['isCorrect'] for o in qs[0]['options']] == [False, True, False] and not qs[0].get('has_image')


def test_picture_of_question_without_correct_stays_with_its_own_question(tmp_path):
    """Въпрос без верен отговор се качва; снимката му е негова и не бива да се залепи върху предишния въпрос."""
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['ИЗОБРАЖЕНИЕ', 'QUESTION', 'ANSWER_1', 'ANSWER_2'])
    ws.append([None, 'Q1', 'a', 'b'])
    ws.append([None, 'Q2 without correct', 'a', 'b'])
    ws['C2'].font = BOLD
    _put(ws, _png('red'), 'A2')
    _put(ws, _png('blue', (60, 40)), 'A3')                 # снимка на пропуснатия въпрос
    p = tmp_path / 'skip.xlsx'; wb.save(p)
    qs = parse_xls_colors(str(p))
    assert len(qs) == 2 and [n['id'] for n in qs.no_correct] == [2]
    assert Image.open(io.BytesIO(qs[0]['_image_data'][0])).size == (40, 30)    # остава собствената снимка на Q1
    assert Image.open(io.BytesIO(qs[1]['_image_data'][0])).size == (60, 40)    # снимката на Q2 е при Q2
