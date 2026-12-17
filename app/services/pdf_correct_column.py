"""PDF с таблица: заглавен ред, колона на въпроса, колона „Correct answer“ и сверяването ѝ с удебелените/оцветените отговори.

Колоната с верните отговори (заглавие Correct answer / Верен отговор …) НЕ е отговор на въпроса — не се чете като отговор.
Верният отговор е отбелязаният в самия текст: цвят или удебеляване (цветът е с предимство, удебеленото се брои само когато е на
част от отговорите — както при Excel). Колоната служи за сверяване:
  * нищо не е отбелязано в текста -> верен е отговорът от колоната;
  * отбелязаният отговор е същият като в колоната -> всичко е наред;
  * отбелязаното и колоната се различават -> остава отбелязаното в текста, а въпросът се показва като несъответствие
    (conflicts) за проверка — нищо не се налучква мълчаливо.
Нищо тук не знае за PDF файла — работи с готови текстове на клетки.
"""
import re

from app.services.test_import_images import _ANSWER_PREFIXES, _QUESTION_HEADERS, correct_answer_column

HEADER_SCAN_ROWS = 6
_LETTERS = {**{ch: i for i, ch in enumerate('abcdefgh')}, **{ch: i for i, ch in enumerate('абвгде')}}


def _norm(text):
    return re.sub(r'\s+', ' ', str(text or '')).strip().upper()


def answer_index(value):
    """0-базиран номер на отговора от клетката на колоната („3“, „3.“, „в“, „c“) или None, ако е празна/непонятна."""
    text = re.sub(r'[.)\s]+$', '', str(value or '').strip()).lower()
    if text.isdigit():
        return int(text) - 1 if int(text) >= 1 else None
    return _LETTERS.get(text) if len(text) == 1 else None


def find_header(rows):
    """(индекс на последния заглавен ред, колона на верните отговори | None, колона на въпроса) или None, ако на страницата няма заглавие.

    rows: текстовете на клетките на първите редове на страницата (списък от списъци). Заглавен ред = някоя колона (и първата — файл без номер) е
    Question/Въпрос и след нея има колона, която започва с Answer/Отговор. Колоните между номера и въпроса (напр. Компетентност —
    категория, слята за много редове) не са нито въпрос, нито отговор. Заглавните редове са всичко до него (заглавия и таблица
    „1 2 3 …“ с номерата на колоните, ако следва)."""
    for i, row in enumerate(rows[:HEADER_SCAN_ROWS]):
        texts = [_norm(t) for t in row]
        qcol = next((c for c in range(len(texts)) if texts[c] in _QUESTION_HEADERS), None)      # колоната на въпроса може да е и първата (файл без колона с номер)
        if qcol is not None and any(t.startswith(_ANSWER_PREFIXES) for t in texts[qcol + 1:]):
            last = i
            nxt = [_norm(t) for t in rows[i + 1]] if i + 1 < len(rows) else []
            if nxt and nxt == [str(n) for n in range(1, len(nxt) + 1)]:      # ред с номерата на колоните
                last = i + 1
            return last, correct_answer_column(texts), qcol
    return None


CATEGORY_HEADERS = ('CATEGORY', 'КАТЕГОРИЯ')


def category_column(rows, header_last, question_col):
    """Колоната „Category/Категория“ преди колоната на въпроса (по заглавните редове до header_last) или None, ако я няма."""
    for row in rows[:header_last + 1]:
        for c in range(min(question_col, len(row))):
            if _norm(row[c]) in CATEGORY_HEADERS:
                return c
    return None


def reconcile(options, value, question_id, row):
    """Сверява отбелязаните отговори с колоната. Променя options само когато нищо не е отбелязано. Връща None или
    {'id', 'row', 'marked': [букви], 'column': буква} при несъответствие."""
    idx = answer_index(value)
    target = next((o for o in options if o.get('_ai') == idx), None) if idx is not None else None
    if target is None:
        return None                                  # колоната е празна/непонятна или сочи отговор, който го няма
    marked = [o for o in options if o['isCorrect']]
    if not marked:
        target['isCorrect'] = True
        return None
    if marked == [target]:
        return None
    return {'id': question_id, 'row': row, 'marked': [o['letter'] for o in marked], 'column': target['letter']}
