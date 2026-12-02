"""Въпроси без отбелязан верен отговор: качват се, но се показват на админа за ръчно отбелязване и не се дават на потребителите.

Единственият източник на истина е самият въпрос (нито един отговор с isCorrect) — няма отделен флаг, който да се разсинхронизира.
"""


def has_correct(question):
    """Има ли въпросът поне един отговор, отбелязан като верен."""
    return any(o.get('isCorrect') for o in question.get('options') or ())


def without_correct(questions):
    """id-тата на въпросите без верен отговор (по ред)."""
    return [q['id'] for q in questions if not has_correct(q)]


def conflicted(questions):
    """id-тата на въпросите, чийто отбелязан отговор не съвпада с колоната „верен отговор“ на файла (q['conflict']; пада при избор в Edit)."""
    return [q['id'] for q in questions if q.get('conflict')]


def playable(questions):
    """Въпросите, които могат да се дават на потребители (имат верен отговор). Останалите чакат админа."""
    return [q for q in questions if has_correct(q)]


def usual_answer_count(questions):
    """Колко отговора има най-често във въпросите на файла (при равенство — по-големият); None, ако няма въпроси с отговори.
    Не е вписана цифра: файл с 3 отговора на въпрос се сравнява с 3, файл с 4 — с 4."""
    counts = [len(q.get('options') or ()) for q in questions if q.get('options')]
    if not counts:
        return None
    return max(set(counts), key=lambda n: (counts.count(n), n))


def few_answers(questions, rows, extra_rows=()):
    """[{'id','row','count','usual'}] за въпросите с по-малко отговори от обичайното за файла (rows[i] = ред на въпрос i във файла).
    extra_rows — редове във файла, които не са въпроси за качване, защото нямат никакви отговори (id = None, count = 0)."""
    usual = usual_answer_count(questions)
    if usual is None:
        return []
    found = [{'id': q['id'], 'row': row, 'count': len(q.get('options') or ()), 'usual': usual}
             for q, row in zip(questions, rows) if len(q.get('options') or ()) < usual]
    found += [{'id': None, 'row': row, 'count': 0, 'usual': usual} for row in extra_rows]
    return sorted(found, key=lambda n: n['row'])


NOTE_KEYS = ('no_correct', 'few_answers', 'joined_rows', 'conflicts')     # какво казва парсерът на админа след качване


def import_notes(questions):
    """{'no_correct', 'few_answers', 'joined_rows', 'conflicts'} от парснатите въпроси — за отговора на качването и за отложеното качване."""
    return {k: list(getattr(questions, k, None) or ()) for k in NOTE_KEYS}


def saved_notes(pending):
    """Същото от записаните данни на отложено качване (липсващо = празно)."""
    return {k: pending.get(k) or [] for k in NOTE_KEYS}
