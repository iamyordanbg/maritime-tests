from app.services.test_import_images import ParsedQuestions
from app.services.upload_preview import count_import


def _qs(pictures_in_file):
    qs = ParsedQuestions([
        {'id': 1, 'question': 'a', 'has_image': True, '_image_data': (b'x', 'png'), 'options': [{'text': 'x'}]},
        {'id': 2, 'question': 'b', 'options': [{'text': 'x', 'has_image': True}, {'text': 'y', 'has_image': True}],
         '_option_images': [(0, (b'1', 'png')), (1, (b'2', 'png'))]},
        {'id': 3, 'question': 'c', 'options': [{'text': 'x'}]},
    ])
    qs.pictures_in_file = pictures_in_file
    return qs


def test_counts_questions_and_pictures_in_questions_and_answers():
    r = count_import(_qs(3))
    assert r == {'questions': 3, 'question_pictures': 1, 'answer_pictures': 2, 'pictures_total': 3,
                 'pictures_in_file': 3, 'pictures_unreadable': 0}


def test_unreadable_is_pictures_in_file_minus_importable_and_unknown_stays_unknown():
    assert count_import(_qs(5))['pictures_unreadable'] == 2
    assert count_import(_qs(None))['pictures_unreadable'] is None
