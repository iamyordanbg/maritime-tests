"""Тест от PDF файл — отделно от Excel четенето (parse_xls_colors само го вика за .pdf, нищо друго не се променя).

Поддържа PDF, получен от таблица (напр. Excel -> „Print to PDF“): мрежата на таблицата е нарисувана с тънки черни
правоъгълници, а текстът е истински текст (не сканирано изображение). Оттам:
  * редове и колони = мрежата на таблицата (не се предполагат размери — взимат се от самия файл);
  * колона 0 = номер на реда, колона 1 = въпрос, останалите = отговори (а, б, в, г ...);
  * верен отговор = текст с цвят, различен от черен, а ако няма такъв — удебеленият (същото правило като при Excel);
  * заглавният ред (Question / answer …) и редът „1 2 3 …“ не са въпроси; колоната на въпроса е там, където е заглавието Question/Въпрос
    (колона с категория преди него не е въпрос и не е отговор); ред само с номер е празен ред — не е грешка; колоната „Correct answer“ не е отговор, а се сверява с
    отбелязаното в текста (виж pdf_correct_column);
  * снимка = изображение в страницата, към клетката, в която е центърът ѝ: в колона на въпроса -> снимка на въпроса,
    в колона на отговор -> снимка на ТОЗИ отговор (attach_pictures — същото като при Excel).
Нищо не се налучква: въпрос без отбелязан верен отговор се качва без верен (questions.no_correct) и се отбелязва ръчно;
ред с номер, но без въпрос, се пропуска и се брои (skipped_count); снимка извън таблицата се брои като непрочетена. Сканиран PDF (само картинки, без текст) се отказва с ясна грешка.
"""
import io
import re

from app.services.pdf_correct_column import HEADER_SCAN_ROWS, category_column, find_header, reconcile
from app.services.pdf_graphics import GRAPHIC_MODE_MIN, page_pictures, tiny_image_count
from app.services.test_import_images import OPT_LETTERS, ParsedQuestions, attach_pictures, mark_correct_by_bold

THIN = 2.5              # pt: правоъгълник по-тънък от това е линия на таблицата
SNAP = 1.5              # pt: линии на по-малко разстояние са една и съща линия
LINE_GAP = 3.0          # pt: думи с центрове на такова разстояние (или по-малко) са на един ред (степен/индекс не чупят реда)
QUESTION_COL = 1                        # колона на въпроса, когато няма заглавен ред (отговорите са след нея)


class PdfLayoutError(ValueError):
    """Файлът не прилича на таблица с въпроси (няма мрежа или текст)."""


def _cluster(values):
    """Сортирани стойности, слети когато са по-близо от SNAP (средна стойност на групата)."""
    groups = []
    for v in sorted(values):
        if groups and v - groups[-1][-1] <= SNAP:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [sum(g) / len(g) for g in groups]


def _is_black(color):
    return color is None or all(c < 0.1 for c in (color if isinstance(color, (tuple, list)) else (color,)))


def grid(page):
    """([x на вертикалните линии], [y на хоризонталните линии]) от тънките черни правоъгълници на страницата."""
    xs, ys = [], []
    for r in page.rects:
        if not r.get('fill') or not _is_black(r.get('non_stroking_color')):
            continue
        w, h = r['x1'] - r['x0'], r['bottom'] - r['top']
        if w <= THIN and h > THIN:
            xs.append((r['x0'] + r['x1']) / 2)
        elif h <= THIN and w > THIN:
            ys.append((r['top'] + r['bottom']) / 2)
    return _cluster(xs), _cluster(ys)


def _cell_of(xs, ys, x, y):
    """(ред, колона) на точка или None, ако е извън мрежата."""
    col = next((i for i in range(len(xs) - 1) if xs[i] <= x < xs[i + 1]), None)
    row = next((i for i in range(len(ys) - 1) if ys[i] <= y < ys[i + 1]), None)
    return None if row is None or col is None else (row, col)


def _page_cells(page, xs, ys):
    """{(ред, колона): [думи]} — думите по клетки (по центъра на думата)."""
    cells = {}
    for w in page.extract_words(extra_attrs=['non_stroking_color', 'fontname']):
        cell = _cell_of(xs, ys, (w['x0'] + w['x1']) / 2, (w['top'] + w['bottom']) / 2)
        if cell:
            cells.setdefault(cell, []).append(w)
    return cells


def _text_marks(words):
    """(текст, оцветен ли е, удебелен ли е): думите по редове отгоре надолу и отляво надясно;
    оцветен/удебелен = поне половината знаци са не-черни / с удебелен шрифт."""
    lines = []
    for w in sorted(words, key=lambda w: w['top'] + w['bottom']):
        mid = (w['top'] + w['bottom']) / 2
        if lines and mid - lines[-1][0] <= LINE_GAP:
            lines[-1][1].append(w)
        else:
            lines.append((mid, [w]))
    words = [w for _mid, line in lines for w in sorted(line, key=lambda w: w['x0'])]
    text = re.sub(r'\s+', ' ', ' '.join(w['text'] for w in words)).strip()
    total = sum(len(w['text']) for w in words)
    marked = sum(len(w['text']) for w in words if not _is_black(w.get('non_stroking_color')))
    bold = sum(len(w['text']) for w in words if 'bold' in str(w.get('fontname', '')).lower())
    return text, bool(total) and marked * 2 >= total, bool(total) and bold * 2 >= total


def _text_and_mark(words):
    """(текст, верен ли е по цвят) — виж _text_marks."""
    text, marked, _bold = _text_marks(words)
    return text, marked


def _decode_picture(obj):
    """PNG на една картинка от страницата (прозрачният фон става бял) или None, ако не се чете."""
    from PIL import Image
    try:
        img = obj.get_bitmap(render=True).to_pil().convert('RGBA')
    except Exception as e:
        print(f"PDF: cannot decode a picture: {e}")
        return None
    canvas = Image.new('RGB', img.size, 'white')           # прозрачният фон става бял (иначе е черен на тъмна тема)
    canvas.paste(img, mask=img.split()[3])
    out = io.BytesIO()
    canvas.save(out, 'PNG')
    return out.getvalue()


def _page_pictures(pdfium_page, raw, xs, ys, page_height):
    """[(ред, колона|None, png_bytes)] на изображенията в страницата; колона/ред None = извън таблицата."""
    found = []
    for obj in pdfium_page.get_objects(filter=[raw.FPDF_PAGEOBJ_IMAGE]):
        left, bottom, right, top = obj.get_bounds()
        data = _decode_picture(obj)
        if data is None:
            found.append((None, None, None))
            continue
        cell = _cell_of(xs, ys, (left + right) / 2, page_height - (top + bottom) / 2)
        found.append((cell[0] if cell else None, cell[1] if cell else None, data))
    return found


def _text_free_page(doc, index, raw):
    """Страница на копие на документа без текстовите обекти (остават мрежата, снимките и чертежите) — за откриване на картинки."""
    page = doc[index]
    for obj in list(page.get_objects(filter=[raw.FPDF_PAGEOBJ_TEXT])):
        page.remove_obj(obj)
    page.gen_content()
    return page


def parse_pdf(filepath, sheet=None):
    """Като parse_xls_colors, но за PDF: ParsedQuestions със снимките (_image_data/_option_images) и броячите им."""
    import pdfplumber
    import pypdfium2 as pdfium
    import pypdfium2.raw as raw

    questions, q_rows, skipped_rows = ParsedQuestions(), [], set()
    pictures, answer_cols, row_base, in_file, text_seen = [], [], 0, 0, False
    correct_col = None                      # колона „Correct answer“ (от заглавния ред; важи и за страниците без заглавие)
    category_col = None                     # колона „Category“ от заглавния ред (текстът ѝ отива в question['category'])
    question_col = QUESTION_COL             # колона на въпроса (от заглавния ред: преди нея може да има колона с категория)
    pdf_plumber, pdf_render = pdfplumber.open(filepath), pdfium.PdfDocument(filepath)
    # файл с хиляди дребни картинки (векторна рисунка, разбита на парчета) се чете в „графичен режим“ (виж pdf_graphics); иначе — както винаги
    graphic_mode = sum(tiny_image_count(p, raw) for p in pdf_render) >= GRAPHIC_MODE_MIN
    pdf_no_text = pdfium.PdfDocument(filepath) if graphic_mode else None
    try:
        for index, (page, rpage) in enumerate(zip(pdf_plumber.pages, pdf_render)):
            xs, ys = grid(page)
            if graphic_mode and len(xs) >= 2 and len(ys) >= 2:
                pics = page_pictures(_text_free_page(pdf_no_text, index, raw), xs, ys)
            else:
                pics = _page_pictures(rpage, raw, xs, ys, page.height)
            in_file += len(pics)
            if len(xs) < question_col + 3 or len(ys) < 2:            # страница без таблица (напр. празна)
                continue
            text_seen = text_seen or bool(page.chars)
            cells = _page_cells(page, xs, ys)
            head_rows = [[_text_and_mark(cells.get((r, c), []))[0] for c in range(len(xs) - 1)]
                         for r in range(min(HEADER_SCAN_ROWS, len(ys) - 1))]
            header = find_header(head_rows)
            first_row = 0 if header is None else header[0] + 1       # заглавните редове не са въпроси
            if header:
                question_col = header[2]                             # колоните преди въпроса (категория) не са въпрос и не са отговор
                if header[1] is not None:
                    correct_col = header[1]
                category_col = category_column(head_rows, header[0], question_col)      # само за четене; решава се при записа (apply_category_tags)
                if len(xs) < question_col + 3:                       # заглавие, но без отговори: не е таблица с въпроси
                    continue
            page_correct = correct_col if correct_col is not None and correct_col < len(xs) - 1 else None
            cols = [c for c in range(question_col + 1, len(xs) - 1) if c != page_correct]    # колоната с верните не е отговор
            answer_cols = answer_cols or cols
            pic_cells = {(r, c) for r, c, _d in pics if r is not None}
            for r in range(first_row, len(ys) - 1):
                row_no = row_base + r + 1
                q_text, _m = _text_and_mark(cells.get((r, question_col), []))
                # съдържание = въпрос, отговори или снимка; номерът, категорията и колоната „Correct answer“ не са съдържание
                has_content = any(cells.get((r, c)) for c in range(question_col, len(xs) - 1) if c != page_correct) \
                    or any(cell[0] == r for cell in pic_cells)
                if not q_text and (r, question_col) not in pic_cells:      # въпрос само със снимка е въпрос; ред без въпрос — не
                    letter_only = question_col == 0 and page_correct is not None and bool(cells.get((r, page_correct)))
                    if (has_content or letter_only) and (cells.get((r, 0)) or question_col == 0):
                        skipped_rows.add(row_no)                           # има номер (или няма колона с номер) и отговори, но няма въпрос: пропуска се и се брои
                    continue                                               # иначе е празен ред — тих, не е грешка
                options = []
                for ai, c in enumerate(cols):
                    text, marked, bold = _text_marks(cells.get((r, c), []))
                    if not text and (r, c) not in pic_cells:
                        continue
                    options.append({'letter': OPT_LETTERS[len(options)] if len(options) < len(OPT_LETTERS) else 'x',
                                    'text': text, 'isCorrect': marked, '_bold': bold, '_ai': ai})
                if not options:
                    skipped_rows.add(row_no)
                    continue
                mark_correct_by_bold(options)                              # цвят има предимство; иначе удебеленият (ако не са всички)
                q_id = len(questions) + 1
                conflict = None
                if page_correct is not None:                               # сверяване с колоната „Correct answer“
                    conflict = reconcile(options, _text_and_mark(cells.get((r, page_correct), []))[0], q_id, row_no)
                q_rows.append(row_no)
                category = _text_and_mark(cells.get((r, category_col), []))[0] if category_col is not None else ''
                questions.append({'id': q_id, 'question': q_text, 'options': options, **({'category': category} if category else {})})
                if page_correct is not None and conflict:
                    questions.add_conflict(questions[-1], conflict)
                if not any(o['isCorrect'] for o in options):
                    questions.mark_no_correct(questions[-1], row_no)       # качва се; верният се отбелязва ръчно
            pictures.extend((row_base + r + 1, c, data) for r, c, data in pics if r is not None)
            row_base += len(ys) - 1
    finally:
        pdf_plumber.close()
        pdf_render.close()
        if pdf_no_text is not None:
            pdf_no_text.close()
    if not text_seen:
        raise PdfLayoutError('The PDF has no table with readable text (a scanned PDF cannot be imported)')
    questions.picture_stats = attach_pictures(questions, q_rows, pictures, [c for c in answer_cols], '_ai', skipped_rows)
    questions.pictures_in_file = in_file
    questions.skipped_count = len(skipped_rows)
    for q in questions:
        for o in q['options']:
            o.pop('_ai', None)
            o.pop('_bold', None)
    print(f"PDF: {len(questions)} questions, {len(questions.no_correct)} without correct answer, {len(skipped_rows)} rows skipped, "
          f"{questions.picture_stats} of {in_file} pictures attached")
    return questions
