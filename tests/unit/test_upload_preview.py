from app.services.test_import_images import ParsedQuestions
from app.services.upload_preview import count_import


def _qs(pictures_in_file, stats):
    qs = ParsedQuestions([{'id': 1, 'question': 'a', 'options': []}, {'id': 2, 'question': 'b', 'options': []},
                          {'id': 3, 'question': 'c', 'options': []}])
    qs.pictures_in_file, qs.picture_stats = pictures_in_file, stats
    return qs


def test_counts_questions_and_pictures_in_questions_and_answers():
    r = count_import(_qs(5, {'question': 3, 'answer': 2}))
    assert r == {'questions': 3, 'question_pictures': 3, 'answer_pictures': 2, 'pictures_total': 5,
                 'pictures_in_file': 5, 'pictures_unreadable': 0, 'images_stored': 0, 'pictures_merged': 5, 'merged_places': [], 'questions_conflicts': 0, 'conflicts': [],
                 'questions_no_correct': 0, 'no_correct': [], 'questions_few_answers': 0, 'few_answers': [], 'questions_joined': 0, 'joined_rows': [], 'questions_skipped': None, 'text_boxes_in_file': None, 'text_boxes_in_answers': 0, 'text_boxes_in_questions': 0, 'text_boxes_unread': None}


def test_merged_pictures_are_reported():
    qs = _qs(5, {'question': 4, 'answer': 1})
    qs[0]['_image_data'] = (b'x', 'png')                       # 3 снимки слепени в 1
    qs[1]['_image_data'] = (b'y', 'png')
    qs[1]['_option_images'] = [(0, (b'z', 'png'))]
    r = count_import(qs)
    assert r['images_stored'] == 3 and r['pictures_merged'] == 2 and r['pictures_total'] == 5


def test_unreadable_is_pictures_in_file_minus_attached_and_unknown_stays_unknown():
    assert count_import(_qs(8, {'question': 3, 'answer': 2}))['pictures_unreadable'] == 3
    assert count_import(_qs(None, {'question': 3, 'answer': 2}))['pictures_unreadable'] is None
