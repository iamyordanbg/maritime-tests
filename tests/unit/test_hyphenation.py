"""Soft hyphens in the question / answer texts of every page that shows them."""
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


def test_english_words_are_split_too_but_not_abbreviations():
    out = soften('Your responsibilities under SOLAS and GMDSS')
    assert 'respon' + SOFT_HYPHEN in out and 'SOLAS' in out and 'GMDSS' in out and 'under' in out


def test_every_page_that_shows_questions_has_the_break_places(client, db, basic_user):
    import json
    from datetime import datetime
    from app.models.plan_grant import PlanGrant
    from app.models.result import TestResult
    from app.models.test import Test
    test = db.session.get(Test, PlanGrant.query.filter_by(user_id=basic_user.id).first().library_test_id)
    test.questions_json = json.dumps([{'id': i, 'question': 'Производителността', 'options': [{'letter': 'A', 'text': 'вентилаторите', 'isCorrect': True},
                                                                                            {'letter': 'B', 'text': 'трюмовете', 'isCorrect': False}]} for i in (1, 2)])
    test.administration = None          # whatever the administration is
    db.session.commit()
    rows = [TestResult(user_id=basic_user.id, test_id=test.id, score=1, total=2, percent=50, passed=False, answers_json='{"1": 1, "2": 0}', test_type='test',
                       duration=1, question_ids_json='[1, 2]', taken_at=datetime.utcnow()) for _ in range(2)]
    db.session.add_all(rows)
    db.session.commit()
    word = soften('Производителността')

    def without(paths):
        pages = [(p, client.get(p).get_data(as_text=True)) for p in paths]
        return [p for p, html in pages if word not in html and json.dumps(word)[1:-1] not in html]
    assert without([f'/demo/test/{test.id}?mode={m}' for m in ('test', 'mix', 'simulator')]) == []
    client.post('/login', data={'email': basic_user.email, 'password': 'Test123'}, headers={'X-Requested-With': 'XMLHttpRequest'})
    assert without([f'/test/{test.id}{p}' for p in ('', '?shuffle=true', '/simulator', '/mistakes', '/all-mistakes')]
                   + [f'/all-mistakes/{test.id}/review', f'/result/{rows[0].id}']) == []
    for r in rows:
        db.session.delete(r)
    db.session.commit()
