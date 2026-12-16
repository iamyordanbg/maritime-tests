"""Етикетът на режима пред въпроса (INL / INT / INT/INL) и администрацията MA USA."""
import json

from app.services.administration import ADMINISTRATIONS, is_valid, shows_category_tags
from app.services.demo import public_questions
from app.services.question_tag import split_tag, with_tags


def test_split_tag_takes_only_a_leading_known_tag():
    assert split_tag('[INL] Which light?') == ('INL', 'Which light?')
    assert split_tag('[INT] A vessel') == ('INT', 'A vessel')
    assert split_tag('[INT/INL]   A vessel') == ('INT/INL', 'A vessel')
    assert split_tag('Which [INL] light?') == (None, 'Which [INL] light?')       # in the middle: not a tag
    assert split_tag('[XYZ] text') == (None, '[XYZ] text')
    assert split_tag(None) == (None, None)


def test_with_tags_moves_the_tag_out_of_the_text_and_keeps_untagged_questions():
    qs = [{'id': 1, 'question': '[INL] A?', 'options': []}, {'id': 2, 'question': 'B?', 'options': []}]
    out = with_tags(qs)
    assert out[0]['question'] == 'A?' and out[0]['tag'] == 'INL'
    assert out[1] == {'id': 2, 'question': 'B?', 'options': []} and 'tag' not in out[1]
    assert qs[0]['question'] == '[INL] A?'                                       # the stored questions are not changed


def test_ma_usa_is_a_valid_administration_and_only_it_shows_tags():
    assert is_valid('US') and ADMINISTRATIONS['US'] == 'MA USA' and is_valid('BG')
    assert shows_category_tags('US') and not shows_category_tags('BG') and not shows_category_tags(None)


def test_public_questions_keep_the_tag():
    out = public_questions([{'id': 1, 'question': 'A?', 'tag': 'INT', 'options': [{'letter': 'a', 'text': 'x', 'isCorrect': True}]}])
    assert out[0]['tag'] == 'INT' and 'isCorrect' not in out[0]['options'][0]


def _test_with(db, administration):
    from app.models.test import Test
    qs = [{'id': 1, 'question': '[INL] Which light shall be shown?', 'options': [{'letter': c, 'text': f'o{c}', 'isCorrect': c == 'a'} for c in 'abcd']},
          {'id': 2, 'question': 'No tag question?', 'options': [{'letter': c, 'text': f'o{c}', 'isCorrect': c == 'a'} for c in 'abcd']}]
    t = Test(title='Rules of the Road', category='deck', level='Operational Level', administration=administration,
             questions_json=json.dumps(qs), question_count=2)
    db.session.add(t)
    db.session.commit()
    return t


def test_only_ma_usa_tests_get_the_tag(db):
    us = _test_with(db, 'US').get_playable_questions()
    assert us[0]['tag'] == 'INL' and us[0]['question'] == 'Which light shall be shown?' and 'tag' not in us[1]
    bg = _test_with(db, 'BG').get_playable_questions()
    assert 'tag' not in bg[0] and bg[0]['question'].startswith('[INL]')           # a Bulgarian test is shown exactly as stored
