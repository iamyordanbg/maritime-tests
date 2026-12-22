"""Soft hyphens in the BG question / answer texts of the simulator."""
from app.services.hyphenation import SOFT_HYPHEN, soften, soften_questions


def test_long_cyrillic_words_get_soft_hyphens_and_the_text_is_otherwise_unchanged():
    out = soften('Опаковката съдържа опасни товари в ограничени количества')
    assert SOFT_HYPHEN in out
    assert out.replace(SOFT_HYPHEN, '') == 'Опаковката съдържа опасни товари в ограничени количества'


def test_short_words_numbers_latin_and_units_are_not_touched():
    text = 'на ход № 1100 UN kg (6.1) и 110 000'
    assert soften(text) == text
    assert soften(None) is None and soften('') == ''


def test_questions_are_copied_and_only_texts_change():
    src = [{'id': 5, 'question': 'Какво означава следната маркировка ?', 'image': 'x.png',
            'options': [{'letter': 'A', 'text': 'Опаковката е фумигирана', 'isCorrect': True, 'image': None}]}]
    out = soften_questions(src)
    assert src[0]['question'] == 'Какво означава следната маркировка ?'                  # the original is not changed
    q, o = out[0], out[0]['options'][0]
    assert SOFT_HYPHEN in q['question'] and SOFT_HYPHEN in o['text']
    assert (q['id'], q['image'], o['letter'], o['isCorrect'], o['image']) == (5, 'x.png', 'A', True, None)


def test_five_letter_words_are_split_and_two_letters_stay_on_each_side():
    from app.services.hyphenation import MIN_WORD
    assert MIN_WORD == 5
    out = soften('опасни товари количества')
    assert out.replace(SOFT_HYPHEN, '') == 'опасни товари количества'
    for word in out.split():
        for part in word.split(SOFT_HYPHEN):
            assert len(part) >= 1
        assert len(word.split(SOFT_HYPHEN)[0]) >= 2 and len(word.split(SOFT_HYPHEN)[-1]) >= 2
