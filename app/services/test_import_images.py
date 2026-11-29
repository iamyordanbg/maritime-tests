"""Четене на тестови файлове с ОТДЕЛНА колона за снимки пред въпроса (напр. МППСМ-72).

Формат (разпознава се по заглавния ред, ред 1):
    ИЗОБРАЖЕНИЕ | QUESTION | ANSWER_1 | ANSWER_2 | ANSWER_3 | ANSWER_4 | CORRECT_ANSWER ...
- въпросът е в колоната QUESTION/ВЪПРОС; отговорите са САМО в колоните ANSWER*/ОТГОВОР* (останалите колони се игнорират);
- верен е отговорът с УДЕБЕЛЕН шрифт; въпрос без удебелен отговор се пропуска (не се налучква верен отговор);
- снимка в колоната ИЗОБРАЖЕНИЕ = снимка на въпроса (q['_image_data']); снимка в колона на отговор = снимка на ТОЗИ отговор
  (q['_option_images'] = [(индекс, (bytes, fmt))], options[i]['has_image'] = True). Текстът на отговорите не се променя.
  collect_images() изважда всички снимки от въпросите и връща плосък списък (image_id, (bytes, fmt)) за save_test_images().
Файлове без такава заглавна колона НЕ се обработват тук - ползва се старото четене (parse_xls_colors).
"""
import bisect
from collections import defaultdict

OPT_LETTERS = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h']


class ParsedQuestions(list):
    """Списък от въпроси + колко снимки има във файла (pictures_in_file; None = неизвестно) — за предупреждение при непрочетени."""
    pictures_in_file = None
_IMAGE_HEADERS = {'ИЗОБРАЖЕНИЕ', 'ИЗОБРАЖЕНИЯ', 'IMAGE', 'IMAGES'}
_QUESTION_HEADERS = {'QUESTION', 'ВЪПРОС'}
_ANSWER_PREFIXES = ('ANSWER', 'ОТГОВОР')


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


def _images_by_row(ws, layout, extra=()):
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
    for row, col, data, _fmt_unused in extra:       # снимки, които openpyxl не чете (EMF)
        if col in layout['answer_cols']:
            rows[row]['a'].setdefault(layout['answer_cols'].index(col), data)
        else:
            rows[row]['q'].append(data)
    return rows


def parse_image_layout(ws, layout, extra_images=()):
    """Списък от въпроси като parse_xls_colors: {'id','question','options',['has_image','_image_data']}."""
    images = _images_by_row(ws, layout, extra_images)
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
        if img_row in skipped:      # снимката е на въпрос без верен отговор (пропуснат) — не се лепи върху друг въпрос
            continue
        idx = bisect.bisect_right(q_rows, img_row) - 1
        if idx < 0:
            continue
        q, entry = questions[idx], images[img_row]
        if entry['q']:
            q['has_image'], q['_image_data'] = True, (entry['q'][0], _fmt(entry['q'][0]))
        if entry['a'] and q_rows[idx] == img_row:
            for o_idx, opt in enumerate(q['options']):
                data = entry['a'].get(opt['_ans_idx'])
                if data:
                    opt['has_image'] = True
                    q.setdefault('_option_images', []).append((o_idx, (data, _fmt(data))))
    for q in questions:
        for o in q['options']:
            o.pop('_ans_idx', None)
    if skipped:
        print(f"PARSE: {len(skipped)} rows skipped (no bold correct answer): {skipped[:20]}")
    return questions


def collect_images(questions):
    """Изважда _image_data и _option_images от въпросите (на място) и връща [(image_id, (bytes, fmt))]."""
    from app.utils.images import option_image_id
    items = []
    for q in questions:
        if '_image_data' in q:
            items.append((q['id'], q.pop('_image_data')))
        for o_idx, payload in q.pop('_option_images', []):
            items.append((option_image_id(q['id'], o_idx), payload))
    return items


def attach_images_by_row(questions, q_rows, image_map):
    """Свързва снимките с въпросите по НАЙ-БЛИЗКИЯ ПРЕДХОЖДАЩ ред на въпрос (общо за .xlsx и .xls).
    q_rows: редовете на въпросите (1-базирани, нарастващи), image_map: {ред: (bytes, fmt)}."""
    for img_row, payload in image_map.items():
        idx = bisect.bisect_right(q_rows, img_row) - 1
        if idx >= 0:
            questions[idx]['has_image'] = True
            questions[idx]['_image_data'] = payload


HEADER_SCAN_ROWS = 5
_ANSWER_WORDS = ('ОТГОВОР', 'ANSWER')


def first_data_row(rows):
    """Индекс (0-базиран) на първия ред с въпрос за стария формат (въпрос в колона A).

    rows: стойностите на клетките на първите редове. Ако сред първите няколко реда има заглавен ред
    (клетките вдясно от първата започват с ОТГОВОР/ANSWER — най-малко две), данните почват под него.
    Иначе — както преди: ред 2 (индекс 1), ред 1 е заглавие."""
    for i, row in enumerate(rows[:HEADER_SCAN_ROWS]):
        marks = sum(1 for v in row[1:] if str(v or '').strip().upper().startswith(_ANSWER_WORDS))
        if marks >= 2:
            return max(i + 1, 1)
    return 1


def mark_correct_by_bold(options):
    """Старият формат (въпрос в колона A): ако няма отговор, отбелязан с цвят, верният е УДЕБЕЛЕНИЯТ.
    Удебеляване се брои само когато е на част от отговорите (ако всички са удебелени, това не е отбелязване)."""
    if any(o['isCorrect'] for o in options):
        return
    bold = [o for o in options if o.get('_bold')]
    if 0 < len(bold) < len(options):
        for o in bold:
            o['isCorrect'] = True


_XLS_AUTOMATIC_COLOURS = (8, 32767, 64)     # xlrd colour_index: черно, "автоматичен" цвят, системен цвят на текст


def is_marked_xls_colour(colour_index):
    """В .xls верен отговор е само с реален цвят; черният и „автоматичният“ цвят (32767) не са отбелязване."""
    return colour_index not in _XLS_AUTOMATIC_COLOURS


def old_format_columns(header_row, ncols):
    """(колона на въпроса, [колони на отговорите], по_заглавие) за стария формат.

    Ако заглавният ред има колона QUESTION/ВЪПРОС и най-малко две колони ANSWER*/ОТГОВОР*, ползват се САМО те
    (колони като CODE/NO/CORRECT_ANSWER се пропускат). Иначе — както преди: въпрос в колона A, отговори във всички останали."""
    heads = [str(v or '').strip().upper() for v in (header_row or [])]
    q = next((i for i, h in enumerate(heads) if h in _QUESTION_HEADERS), None)
    answers = [i for i, h in enumerate(heads) if h.startswith(_ANSWER_PREFIXES)]
    if q is not None and len(answers) >= 2:
        return q, answers, True
    return 0, list(range(1, ncols)), False


_CORRECT_HEADERS = ('CORRECT_ANSWER', 'CORRECT ANSWER', 'CORRECT', 'ВЕРЕН ОТГОВОР', 'ВЕРНИЯТ ОТГОВОР', 'ПРАВИЛЕН ОТГОВОР')


def correct_answer_column(header_row):
    """Индекс на колоната с номера на верния отговор (CORRECT_ANSWER и сходни), или None."""
    heads = [str(v or '').strip().upper() for v in (header_row or [])]
    return next((i for i, h in enumerate(heads) if h in _CORRECT_HEADERS), None)


def apply_correct_number(options, value):
    """Ако колоната съдържа номер на отговор (1 = ANSWER_1 ...), той е единственият верен — има предимство
    пред цветовете. Връща True, ако номерът е приложен. Празна/непознат номер -> нищо не се променя."""
    try:
        n = int(float(str(value).strip().replace(',', '.')))
    except (ValueError, TypeError):
        return False
    hit = [o for o in options if o.get('_ai') == n - 1]
    if not hit:
        return False
    for o in options:
        o['isCorrect'] = o is hit[0]
    return True
