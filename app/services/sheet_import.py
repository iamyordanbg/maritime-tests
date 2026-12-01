"""Файл с няколко листа: списък на листовете, брой въпроси и снимки на всеки лист, и качване на няколко листа наведнъж.

Парсването на един лист е parse_xls_colors(filepath, sheet) — тук само се обхождат листовете. Нищо тук не знае за HTTP.
"""
import os


def sheet_names(filepath):
    """Имената на листовете по ред. Индексът в списъка е индексът, който приема parse_xls_colors(filepath, sheet)."""
    if filepath.lower().endswith('.pdf'):
        return [os.path.basename(filepath)]          # PDF е един „лист“ — таблицата във файла
    if filepath.endswith('.xlsx'):
        from app.services.xlsx_rich import open_workbook
        wb = open_workbook(filepath, read_only=True)
        try:
            return [ws.title for ws in wb.worksheets]
        finally:
            wb.close()
    import xlrd
    wb = xlrd.open_workbook(filepath, on_demand=True)
    try:
        return list(wb.sheet_names())
    finally:
        wb.release_resources()


def scan_sheets(filepath, parse, count):
    """Брои въпросите и снимките на ВСЕКИ лист. parse(filepath, i) -> въпроси; count(въпроси) -> dict с броячите.
    Лист, който не може да се прочете, се връща с поле error (останалите листове се броят нормално)."""
    result = []
    for i, name in enumerate(sheet_names(filepath)):
        row = {'index': i, 'name': name}
        try:
            row.update(count(parse(filepath, i)))
        except Exception as e:                      # един повреден лист не спира броенето на другите
            row.update({'questions': 0, 'error': str(e)})
        result.append(row)
    return result


def totals(sheets):
    """Общи суми за листовете, които имат въпроси (само те се качват)."""
    keys = ('questions', 'question_pictures', 'answer_pictures', 'pictures_total', 'images_stored', 'pictures_merged')
    used = [s for s in sheets if s.get('questions')]
    out = {k: sum(s.get(k) or 0 for s in used) for k in keys}
    out['pictures_in_file'] = sum(s.get('pictures_in_file') or 0 for s in used)
    for k in ('text_boxes_in_file', 'text_boxes_in_answers', 'text_boxes_in_questions', 'text_boxes_unread'):
        out[k] = sum(s.get(k) or 0 for s in used)
    out['questions_no_correct'] = sum(s.get('questions_no_correct') or 0 for s in used)
    out['questions_few_answers'] = sum(s.get('questions_few_answers') or 0 for s in used)
    out['questions_conflicts'] = sum(s.get('questions_conflicts') or 0 for s in used)
    out['questions_joined'] = sum(s.get('questions_joined') or 0 for s in used)
    out['questions_skipped'] = sum(s.get('questions_skipped') or 0 for s in used)
    out['pictures_unreadable'] = sum(s.get('pictures_unreadable') or 0 for s in used)
    return out


def sheet_title(base, name, several):
    """Заглавие на теста: при един лист — без промяна; при няколко — '<заглавие> - <лист>'."""
    return f"{base} - {str(name).strip()}" if several else base


def free_title(title, exists):
    """Първото свободно заглавие: title, а ако е заето — 'title (1)', 'title (2)'... exists(t) -> bool."""
    if not exists(title):
        return title
    n = 1
    while exists(f"{title} ({n})"):
        n += 1
    return f"{title} ({n})"
