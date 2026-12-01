"""Преглед на файл преди качване: колко въпроса и колко снимки (във въпросите и в отговорите) ще се импортират.

Работи върху същия резултат на парсването като истинското качване (parse_xls_colors), затова числата съвпадат с това,
което ще бъде записано. Нищо не се записва.
"""
from app.services.test_import_images import unreadable_pictures, unread_text_boxes


def count_import(questions):
    """dict с броячите за списък от парснати въпроси (ParsedQuestions). Снимките се броят като във файла:
    няколко снимки на едно място са няколко (в теста се слепват в една)."""
    stats = getattr(questions, 'picture_stats', None) or {'question': 0, 'answer': 0}
    boxes = getattr(questions, 'text_box_stats', None) or {'question': 0, 'answer': 0}
    stored = sum(1 for q in questions if q.get('_image_data')) + sum(len(q.get('_option_images', [])) for q in questions)
    return {
        'images_stored': stored,                                       # колко снимки (записи) ще бъдат записани в теста
        'pictures_merged': stats['question'] + stats['answer'] - stored,   # снимки, слепени с друга на същото място
        'merged_places': list(getattr(questions, 'merged_places', ())),    # [{'id', 'row', 'where', 'count'}] къде точно (въпрос в приложението + ред във файла)
        'questions': len(questions),
        'question_pictures': stats['question'],
        'answer_pictures': stats['answer'],
        'pictures_total': stats['question'] + stats['answer'],
        'pictures_in_file': getattr(questions, 'pictures_in_file', None),
        'pictures_unreadable': unreadable_pictures(questions),
        'questions_no_correct': len(getattr(questions, 'no_correct', ())),   # качват се без верен отговор; админът ги отбелязва
        'no_correct': list(getattr(questions, 'no_correct', ())),            # [{'id': номер на въпроса в приложението, 'row': ред във файла}]
        'questions_few_answers': len(getattr(questions, 'few_answers', ())),   # по-малко отговори от обичайното за файла
        'few_answers': list(getattr(questions, 'few_answers', ())),            # [{'id' (None = ред без отговори, не се качва), 'row', 'count', 'usual'}]
        'questions_conflicts': len(getattr(questions, 'conflicts', ())),     # PDF: отбелязан отговор различен от колоната „Correct answer“
        'conflicts': list(getattr(questions, 'conflicts', ())),              # [{'id', 'row', 'marked': [букви], 'column': буква}]
        'questions_joined': len(getattr(questions, 'joined_rows', ())),        # двуредови въпроси, залепени в един
        'joined_rows': list(getattr(questions, 'joined_rows', ())),            # [{'id', 'rows'}]
        'questions_skipped': getattr(questions, 'skipped_count', None),    # редове без въпрос/верен отговор (PDF); None = не се следи
        'text_boxes_in_file': getattr(questions, 'text_boxes_in_file', None),      # плаващи текстови кутийки (формули)
        'text_boxes_in_answers': boxes['answer'],
        'text_boxes_in_questions': boxes['question'],
        'text_boxes_unread': unread_text_boxes(questions),
    }
