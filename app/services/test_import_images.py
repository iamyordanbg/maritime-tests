"""Четене на тестови файлове с ОТДЕЛНА колона за снимки пред въпроса (напр. МППСМ-72).

Формат (разпознава се по заглавния ред, ред 1):
    ИЗОБРАЖЕНИЕ | QUESTION | ANSWER_1 | ANSWER_2 | ANSWER_3 | ANSWER_4 | CORRECT_ANSWER ...
- въпросът е в колоната QUESTION/ВЪПРОС; отговорите са САМО в колоните ANSWER*/ОТГОВОР* (останалите колони се игнорират);
- верен е отговорът с УДЕБЕЛЕН шрифт; въпрос без удебелен отговор се пропуска (не се налучква верен отговор);
- снимка в колоната ИЗОБРАЖЕНИЕ = снимка на въпроса; снимки в колоните на отговорите = снимки на отговорите.
  Моделът пази една снимка на въпрос, затова снимките на отговорите се събират в ЕДНА картинка: снимката на въпроса
  най-горе, отдолу отговорите, означени A) B) C) D) както са показани в сайта; текстът на такъв отговор е "Фигура A" и т.н.
Файлове без такава заглавна колона НЕ се обработват тук - ползва се старото четене (parse_xls_colors).
"""
import bisect
import io
from collections import defaultdict

OPT_LETTERS = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h']
_IMAGE_HEADERS = {'ИЗОБРАЖЕНИЕ', 'ИЗОБРАЖЕНИЯ', 'IMAGE', 'IMAGES'}
_QUESTION_HEADERS = {'QUESTION', 'ВЪПРОС'}
_ANSWER_PREFIXES = ('ANSWER', 'ОТГОВОР')
_PLACEHOLDER_TEXTS = {'', 'фигура', 'figure', 'image', 'изображение'}
_MAX_COMPOSITE_WIDTH = 1600


def detect_layout(ws):
    """dict(image_col, question_col, answer_cols) (0-базирани индекси на колони) или None за стария формат."""
    header = [str(c.value).strip().upper() if c.value is not None else '' for c in ws[1]]
    image_col = next((i for i, h in enumerate(header) if h in _IMAGE_HEADERS), None)
    question_col = next((i for i, h in enumerate(header) if h in _QUESTION_HEADERS), None)
    answer_cols = [i for i, h in enumerate(header) if h.startswith(_ANSWER_PREFIXES)]
    if image_col is None or question_col is None or not answer_cols:
        return None
    return {'image_col': image_col, 'question_col': question_col, 'answer_cols': answer_cols}


def _image_bytes(img):
    try:
        return img._data()
    except Exception:
        try:
            return img.ref.blob
        except Exception:
            return bytes(img.ref._data)


def _fmt(data):
    return 'jpg' if data[:2] == b'\xff\xd8' else 'png'


def _images_by_row(ws, layout):
    """{ред_в_листа: {'q': [bytes], 'a': {индекс_на_отговор: bytes}}} по анкера на всяка снимка."""
    rows = defaultdict(lambda: {'q': [], 'a': {}})
    for img in getattr(ws, '_images', []):
        try:
            anchor = img.anchor
            if getattr(anchor, '_from', None) is None:
                print(f"PARSE: image with unsupported anchor {type(anchor).__name__} skipped")
                continue
            row, col, data = anchor._from.row + 1, anchor._from.col, _image_bytes(img)
            if col in layout['answer_cols']:
                rows[row]['a'][layout['answer_cols'].index(col)] = data
            else:
                rows[row]['q'].append(data)
        except Exception as e:  # една лоша снимка не бива да спира целия файл
            print(f"PARSE: image error: {e}")
    return rows


def _compose(question_png_list, answer_images, letters):
    """Една картинка: снимка(и) на въпроса горе, отговорите под нея с етикети A) B) ..."""
    from PIL import Image, ImageDraw, ImageFont
    q_imgs = [Image.open(io.BytesIO(b)).convert('RGB') for b in question_png_list[:1]]
    a_imgs = [(letters[i], Image.open(io.BytesIO(b)).convert('RGB')) for i, b in sorted(answer_images.items())]
    font = ImageFont.load_default(size=22)
    gap, label_h = 30, 34
    width = max(sum(im.width for _, im in a_imgs) + gap * (len(a_imgs) + 1),
                max([im.width for im in q_imgs], default=0) + 20)
    height = sum(im.height + 10 for im in q_imgs) + label_h + max(im.height for _, im in a_imgs) + 20
    canvas = Image.new('RGB', (width, height), 'white')
    draw, y = ImageDraw.Draw(canvas), 10
    for im in q_imgs:
        canvas.paste(im, ((width - im.width) // 2, y))
        y += im.height + 10
    x = gap
    for letter, im in a_imgs:
        draw.text((x, y), f"{letter})", fill='black', font=font)
        canvas.paste(im, (x, y + label_h))
        x += im.width + gap
    if canvas.width > _MAX_COMPOSITE_WIDTH:
        ratio = _MAX_COMPOSITE_WIDTH / canvas.width
        canvas = canvas.resize((_MAX_COMPOSITE_WIDTH, int(canvas.height * ratio)))
    buf = io.BytesIO()
    canvas.save(buf, 'PNG')
    return buf.getvalue()


def parse_image_layout(ws, layout):
    """Списък от въпроси като parse_xls_colors: {'id','question','options',['has_image','_image_data']}."""
    images = _images_by_row(ws, layout)
    questions, q_rows, skipped = [], [], []
    for r in range(2, ws.max_row + 1):
        q_text = str(ws.cell(r, layout['question_col'] + 1).value or '').strip()
        if not q_text:
            continue
        options = []
        for col in layout['answer_cols']:
            cell = ws.cell(r, col + 1)
            text = str(cell.value or '').strip()
            if not text and (r not in images or layout['answer_cols'].index(col) not in images[r]['a']):
                continue
            options.append({'letter': OPT_LETTERS[len(options)] if len(options) < len(OPT_LETTERS) else 'x',
                            'text': text, 'isCorrect': bool(cell.font and cell.font.bold),
                            '_ans_idx': layout['answer_cols'].index(col)})
        if not options or not any(o['isCorrect'] for o in options):
            skipped.append(r)
            continue
        q_rows.append(r)
        questions.append({'id': len(questions) + 1, 'question': q_text, 'options': options})
    # снимки: към въпроса на ТОЗИ ред (или най-близкия предхождащ - като в стария формат)
    for img_row in sorted(images):
        idx = bisect.bisect_right(q_rows, img_row) - 1
        if idx < 0:
            continue
        q, entry = questions[idx], images[img_row]
        if entry['a'] and q_rows[idx] == img_row:
            letters = {o['_ans_idx']: o['letter'].upper() for o in q['options']}
            png = _compose(entry['q'], {i: b for i, b in entry['a'].items() if i in letters}, letters)
            for o in q['options']:
                if o['_ans_idx'] in entry['a'] and o['text'].strip().lower() in _PLACEHOLDER_TEXTS:
                    o['text'] = f"Фигура {o['letter'].upper()}"
            q['has_image'], q['_image_data'] = True, (png, 'png')
        elif entry['q']:
            q['has_image'], q['_image_data'] = True, (entry['q'][0], _fmt(entry['q'][0]))
    for q in questions:
        for o in q['options']:
            o.pop('_ans_idx', None)
    if skipped:
        print(f"PARSE: {len(skipped)} rows skipped (no bold correct answer): {skipped[:20]}")
    return questions
