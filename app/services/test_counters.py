"""Броячи на картата на теста в админ панела: 'при качване / сега' за въпросите и за снимките.

Лявото число е записано при качването (Test.questions_at_upload / images_at_upload) и не се променя.
Дясното се чете наново при всяко зареждане на страницата: въпросите — от самия тест, снимките — от TestImage.
Тест, качен преди тази функция, няма записано число: лявото е None (показва се 'N/A'), без измислена стойност.
"""
import json

from app.services.question_review import conflicted, without_correct
from app.services.test_image_counts import image_counts_by_test


def _current_questions(test):
    """Колко въпроса има тестът сега (от самите въпроси). None ако въпросите не могат да се прочетат."""
    try:
        return len(json.loads(test.questions_json))
    except (TypeError, ValueError):
        return None


def _pair(at_upload, now):
    """{'upload': int|None, 'now': int|None, 'state': 'ok'|'diff'|'unknown'} — 'ok' само когато двете числа са равни."""
    if at_upload is None or now is None:
        state = 'unknown'
    else:
        state = 'ok' if at_upload == now else 'diff'
    return {'upload': at_upload, 'now': now, 'state': state}


def _no_correct(test):
    """Колко въпроса на теста са без отбелязан верен отговор (чакат админа). None ако въпросите не могат да се прочетат."""
    try:
        return len(without_correct(json.loads(test.questions_json)))
    except (TypeError, ValueError):
        return None


def _conflicts(test):
    """Колко въпроса на теста чакат проверка, защото отбелязаният отговор не съвпада с колоната „верен отговор“. None ако не се чете."""
    try:
        return len(conflicted(json.loads(test.questions_json)))
    except (TypeError, ValueError):
        return None


def card_counters(tests):
    """{test_id: {'questions': пара, 'images': пара, 'no_correct': брой}} за списък от тестове."""
    images_now = image_counts_by_test()
    return {t.id: {'questions': _pair(t.questions_at_upload, _current_questions(t)),
                   'images': _pair(t.images_at_upload, images_now.get(t.id, 0)),
                   'no_correct': _no_correct(t),
                   'conflicts': _conflicts(t)}
            for t in tests}
