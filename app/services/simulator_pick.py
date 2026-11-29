"""Избор на въпроси за симулатора: покрива целия тест, без повторения, докато има невиждани въпроси.

Правило: за всеки въпрос се брои в колко от ПРЕДАДЕНИТЕ симулатори на този потребител по този тест е участвал;
взимат се въпросите с най-малък брой участия (при равни - на случаен принцип), после редът се разбърква.
Така всяко ново зареждане дава нови въпроси, докато не се изчерпат всички; тогава кръгът започва отначало,
като първо се дават най-рано виждалите се. Не е нужна отделна таблица - ползва се историята в TestResult.
"""
import json
import random
from collections import Counter
from app.models.result import TestResult


def seen_counts(user_id, test_id):
    """Counter {str(question_id): брой предадени симулатори, в които е участвал}."""
    counts = Counter()
    rows = (TestResult.query
            .filter_by(user_id=user_id, test_id=test_id, test_type='simulator')
            .with_entities(TestResult.question_ids_json).all())
    for (raw,) in rows:
        try:
            ids = json.loads(raw or '[]')
        except (TypeError, ValueError):
            continue
        counts.update(str(i) for i in ids)
    return counts


def pick_questions(questions, n, counts=None, rng=random):
    """n въпроса от questions (списък от dict с 'id'): най-рядко виждани първи, разбъркани. Без counts = чисто случаен."""
    pool = list(questions)
    if len(pool) <= n:
        rng.shuffle(pool)
        return pool
    counts = counts or {}
    pool.sort(key=lambda q: (counts.get(str(q.get('id')), 0), rng.random()))
    chosen = pool[:n]
    rng.shuffle(chosen)
    return chosen
