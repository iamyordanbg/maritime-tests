"""Въпроси без отбелязан верен отговор: качват се, но се показват на админа за ръчно отбелязване и не се дават на потребителите.

Единственият източник на истина е самият въпрос (нито един отговор с isCorrect) — няма отделен флаг, който да се разсинхронизира.
"""


def has_correct(question):
    """Има ли въпросът поне един отговор, отбелязан като верен."""
    return any(o.get('isCorrect') for o in question.get('options') or ())


def without_correct(questions):
    """id-тата на въпросите без верен отговор (по ред)."""
    return [q['id'] for q in questions if not has_correct(q)]


def playable(questions):
    """Въпросите, които могат да се дават на потребители (имат верен отговор). Останалите чакат админа."""
    return [q for q in questions if has_correct(q)]
