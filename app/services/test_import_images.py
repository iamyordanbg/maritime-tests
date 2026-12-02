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
import hashlib
import io
from collections import defaultdict

from PIL import Image

from app.services.image_format import prepare_image
from app.services.picture_position import EMU_PER_PX, located
from app.services.text_boxes import attach_text_boxes, text_box_cells

OPT_LETTERS = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h']


class ParsedQuestions(list):
    """Списък от въпроси + колко снимки има във файла (pictures_in_file; None = неизвестно) — за предупреждение при непрочетени.
    picture_stats = {'question': n, 'answer': m} — колко снимки от файла са прикачени към въпроси / отговори."""
    pictures_in_file = None
    picture_stats = None
    text_box_stats = None       # {'question': n, 'answer': m} — текстови кутийки (формули), прикачени към въпроси / отговори
    text_boxes_in_file = None   # колко непразни текстови кутийки има във файла (None = неизвестно)
    skipped_count = None        # редове, които не са въпроси и не се качват (PDF: номер без въпрос); None = не се следи

    def __init__(self, *args):
        super().__init__(*args)
        self.no_correct = []    # [{'id', 'row'}] въпроси без отбелязан верен отговор: качват се, админът ги отбелязва ръчно
        self.few_answers = []   # [{'id', 'row', 'count', 'usual'}] въпроси с по-малко отговори от обичайното за файла (id None = ред без отговори, не се качва)
        self.joined_rows = []   # [{'id', 'rows'}] двуредови въпроси, залепени в един (виж row_blocks)
        self.conflicts = []     # [{'id', 'row', 'marked', 'column'}] PDF: отбелязаният отговор се различава от колоната „Correct answer“ (остава отбелязаният)
        self.merged_places = [] # [{'id', 'row', 'where', 'count'}] места с няколко снимки, слепени в една (where: 'question' или буква на отговор)

    def add_conflict(self, question, conflict):
        """Запомня несъответствие (отбелязан отговор ≠ колоната с верния) и го записва ВЪРХУ самия въпрос — оттам го чете картата на теста и Edit."""
        self.conflicts.append(conflict)
        question['conflict'] = {'marked': conflict['marked'], 'column': conflict['column']}

    def mark_no_correct(self, question, row):
        """Запомня въпрос без верен отговор (вече добавен в списъка) и реда му във файла."""
        self.no_correct.append({'id': question['id'], 'row': row})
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
    return {'image_col': image_col, 'question_col': question_col, 'answer_cols': answer_cols,
            'correct_col': correct_answer_column(header)}        # колона „верен отговор“ (или None) — сверява се с удебеленото


def _image_bytes(img):
    try:
        return img._data()
    except Exception:
        try:
            return img.ref.blob
        except Exception:
            return bytes(img.ref._data)


def sheet_pictures(ws, extra=()):
    """[(ред_1_базиран, колона_0_базирана, bytes)] на ВСИЧКИ снимки в листа (openpyxl + снимки, които openpyxl не чете — EMF)."""
    out = []
    for img in getattr(ws, '_images', []):
        try:
            anchor = img.anchor
            if getattr(anchor, '_from', None) is not None:
                out.append(located((anchor._from.row + 1, anchor._from.col, _image_bytes(img)), _anchor_extent(anchor)))
            elif getattr(anchor, 'pos', None) is not None:
                # AbsoluteAnchor: само Y в EMU -> приблизителен ред; колоната е неизвестна (-1 = снимка на въпроса)
                out.append((int(anchor.pos.y / 190500) + 1, -1, _image_bytes(img)))
            else:
                print(f"PARSE: image with unsupported anchor {type(anchor).__name__} skipped")
        except Exception as e:  # една лоша снимка не бива да спира целия файл
            print(f"PARSE: image error: {e}")
    out.extend(located((item[0], item[1], item[2]), getattr(item, 'extent', None)) for item in extra)
    return out


def _anchor_extent(anchor):
    """extent (виж picture_position) на закачане от openpyxl: от ъгъл до ъгъл или ъгъл + височина; None, ако не е известно."""
    frm, to, ext = anchor._from, getattr(anchor, 'to', None), getattr(anchor, 'ext', None)
    top = (frm.row + 1, (frm.rowOff or 0) / EMU_PER_PX)
    if to is not None:
        return top + (to.row + 1, (to.rowOff or 0) / EMU_PER_PX, 'px')
    if ext is not None and getattr(ext, 'height', None):
        return top + (None, ext.height / EMU_PER_PX, 'px')
    return None


PICTURE_GAP = 8     # пиксели между снимки, слепени в една


def merge_pictures(datas):
    """Една или няколко снимки на ЕДНО място -> (bytes, fmt). Еднакви снимки се смятат за една. Повече от една се
    слепват една под друга (без смаляване, без загуба: PNG), така че нито една снимка от файла не се губи."""
    unique, seen = [], set()
    for d in datas:
        h = hashlib.md5(d).hexdigest()
        if h not in seen:
            seen.add(h)
            unique.append(d)
    if len(unique) == 1:
        return prepare_image(unique[0])
    images = []
    for d in unique:
        try:
            im = Image.open(io.BytesIO(d)); im.load(); images.append(im.convert('RGBA'))
        except Exception as e:
            print(f"IMAGES: cannot read a picture to merge, skipped: {e}")
    if not images:
        return prepare_image(unique[0])
    width = max(i.width for i in images)
    height = sum(i.height for i in images) + PICTURE_GAP * (len(images) - 1)
    canvas = Image.new('RGB', (width, height), 'white')
    y = 0
    for im in images:
        canvas.paste(im, ((width - im.width) // 2, y), im)
        y += im.height + PICTURE_GAP
    out = io.BytesIO()
    canvas.save(out, 'PNG')
    return out.getvalue(), 'png'


def attach_pictures(questions, q_rows, pictures, answer_cols=(), option_key='_ai', skip_rows=()):
    """Свързва ВСИЧКИ снимки с въпросите и отговорите. Връща {'question': n, 'answer': m} (брой снимки от файла).

    pictures: [(ред, колона, bytes)]; q_rows: редовете на въпросите (1-базирани, нарастващи).
    Снимка в колона на отговор, на реда на въпроса, е снимка на ТОЗИ отговор; всяка друга е снимка на най-близкия
    предхождащ въпрос. Няколко снимки на едно място се слепват (merge_pictures). skip_rows — редове на въпроси,
    които не влизат в теста (без верен отговор): снимките им не се лепят върху други въпроси."""
    q_pics, a_pics = defaultdict(list), defaultdict(list)
    for row, col, data in sorted(pictures, key=lambda p: (p[0], p[1])):
        if row in skip_rows:
            continue
        idx = bisect.bisect_right(q_rows, row) - 1
        if idx < 0:
            continue
        if col in answer_cols and q_rows[idx] == row:
            a_pics[(idx, answer_cols.index(col))].append(data)
        else:
            q_pics[idx].append(data)
    stats = {'question': 0, 'answer': 0}
    places = []         # къде няколко снимки са на едно място: номер на въпроса в приложението + ред във файла
    for idx, datas in q_pics.items():
        questions[idx]['has_image'], questions[idx]['_image_data'] = True, merge_pictures(datas)
        stats['question'] += len(datas)
        if len(datas) > 1:
            places.append({'id': questions[idx]['id'], 'row': q_rows[idx], 'where': 'question', 'count': len(datas)})
    for (idx, ans_i), datas in a_pics.items():
        q = questions[idx]
        for o_idx, opt in enumerate(q['options']):
            if opt.get(option_key) == ans_i:
                opt['has_image'] = True
                q.setdefault('_option_images', []).append((o_idx, merge_pictures(datas)))
                stats['answer'] += len(datas)
                if len(datas) > 1:
                    places.append({'id': q['id'], 'row': q_rows[idx], 'where': OPT_LETTERS[o_idx] if o_idx < len(OPT_LETTERS) else '?', 'count': len(datas)})
                break
    if hasattr(questions, 'merged_places'):
        questions.merged_places = sorted(places, key=lambda x: x['row'])
    return stats


def unreadable_pictures(questions):
    """Колко снимки във файла не са прикачени към въпрос/отговор (None = неизвестно)."""
    stats, in_file = getattr(questions, 'picture_stats', None), getattr(questions, 'pictures_in_file', None)
    if in_file is None or stats is None:
        return None
    return max(0, in_file - stats['question'] - stats['answer'])


def unread_text_boxes(questions):
    """Колко текстови кутийки във файла не са прикачени към въпрос/отговор (None = неизвестно)."""
    stats, in_file = getattr(questions, 'text_box_stats', None), getattr(questions, 'text_boxes_in_file', None)
    if in_file is None or stats is None:
        return None
    return max(0, in_file - stats['question'] - stats['answer'])


def parse_image_layout(ws, layout, extra_images=(), boxes=None):
    """Списък от въпроси като parse_xls_colors: {'id','question','options',['has_image','_image_data']}."""
    from app.services.row_blocks import xlsx_blocks, join_text
    from app.services.question_review import few_answers
    pictures = sheet_pictures(ws, extra_images)
    answer_cols, qcol = layout['answer_cols'], layout['question_col']
    content = {(row, col) for row, col, _d in pictures} | {(row, col) for row, col, _t in boxes or ()}
    blocks = xlsx_blocks(ws, qcol, answer_cols, 2, content)       # двуредов въпрос = един (слети клетки / рамка)
    from app.services.picture_position import place_pictures, xlsx_axis
    from app.services.row_blocks import question_rows
    pictures = place_pictures(pictures, question_rows(2, ws.max_row, lambda r: bool(str(ws.cell(r, qcol + 1).value or '').strip()), blocks),
                              blocks, xlsx_axis(ws))                  # снимката е на въпроса, върху който реално се вижда
    boxes = None if boxes is None else blocks.remap(boxes)
    ans_cells = {(row, answer_cols.index(col)) for row, col, _d in pictures if col in answer_cols} | text_box_cells(boxes, answer_cols)
    questions, q_rows, skipped = ParsedQuestions(), [], set()
    for r in range(2, ws.max_row + 1):
        if r in blocks.continued:
            continue
        rows = blocks.rows_of(r)
        q_text = join_text(ws.cell(x, qcol + 1).value for x in rows)
        if not q_text:
            continue
        options = []
        for col in answer_cols:
            cells = [ws.cell(x, col + 1) for x in rows]
            text = join_text(c.value for c in cells)
            if not text and (r, answer_cols.index(col)) not in ans_cells:
                continue
            options.append({'letter': OPT_LETTERS[len(options)] if len(options) < len(OPT_LETTERS) else 'x',
                            'text': text, 'isCorrect': any(bool(c.font and c.font.bold) for c in cells if c.value or c.row == r),
                            '_ans_idx': answer_cols.index(col), '_ai': answer_cols.index(col)})
        if not options:
            skipped.add(r)
            continue
        q_rows.append(r)
        questions.append({'id': len(questions) + 1, 'question': q_text, 'options': options})
        if layout.get('correct_col') is not None:               # сверяване с колоната: нищо удебелено -> решава колоната; различие -> остава удебеленото и въпросът се маркира
            from app.services.pdf_correct_column import reconcile
            conflict = reconcile(options, ws.cell(r, layout['correct_col'] + 1).value, questions[-1]['id'], r)
            if conflict:
                questions.add_conflict(questions[-1], conflict)
        if len(rows) > 1:
            questions.joined_rows.append({'id': len(questions), 'rows': rows})
        if not any(o['isCorrect'] for o in options):
            questions.mark_no_correct(questions[-1], r)          # качва се; верният се отбелязва ръчно
    questions.picture_stats = attach_pictures(questions, q_rows, pictures, answer_cols, '_ans_idx', skipped)
    questions.text_box_stats = attach_text_boxes(questions, q_rows, boxes, answer_cols, '_ans_idx', skipped)
    questions.text_boxes_in_file = None if boxes is None else len(boxes)
    questions.few_answers = few_answers(questions, q_rows, sorted(skipped))
    for q in questions:
        for o in q['options']:
            o.pop('_ans_idx', None)
            o.pop('_ai', None)
    if skipped:
        print(f"PARSE: {len(skipped)} rows skipped (no answers): {sorted(skipped)[:20]}")
    if questions.no_correct:
        print(f"PARSE: {len(questions.no_correct)} questions without a marked correct answer (rows {[n['row'] for n in questions.no_correct][:20]})")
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


def is_marked_font(cell):
    """Цветен (не черен) шрифт на клетка от .xlsx = верен отговор (стар формат)."""
    color = cell.font.color if cell.font else None
    if not color:
        return False
    if color.type == 'rgb':
        from app.services.xlsx_rich import is_chromatic_rgb       # цвят = истински цвят; сивите/черното не отбелязват
        return is_chromatic_rgb(color.rgb)
    return color.type == 'theme' and color.theme not in (0, 1)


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
