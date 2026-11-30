"""Преглед на файл преди качване: колко въпроса и колко снимки (във въпросите и в отговорите) ще се импортират.

Работи върху същия резултат на парсването като истинското качване (parse_xls_colors), затова числата съвпадат с това,
което ще бъде записано. Нищо не се записва.
"""
from app.services.test_import_images import collect_images


def count_import(questions):
    """dict с броячите за списък от парснати въпроси (ParsedQuestions). Променя списъка (изважда снимките), както collect_images."""
    question_pictures = sum(1 for q in questions if q.get('has_image'))
    answer_pictures = sum(1 for q in questions for o in q.get('options', []) if o.get('has_image'))
    to_save = len(collect_images(questions))
    in_file = getattr(questions, 'pictures_in_file', None)
    return {
        'questions': len(questions),
        'question_pictures': question_pictures,
        'answer_pictures': answer_pictures,
        'pictures_total': to_save,
        'pictures_in_file': in_file,
        'pictures_unreadable': max(0, in_file - to_save) if in_file is not None else None,
    }
