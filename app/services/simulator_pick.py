"""Избор на въпроси за симулатора: покрива целия тест, без повторения, докато има невиждани въпроси.

Правило: за всеки въпрос се брои в колко от ПРЕДАДЕНИТЕ симулатори на този потребител по този тест е участвал;
взимат се въпросите с най-малък брой участия. Така всяко ново зареждане дава нови въпроси, докато не се изчерпат
всички; тогава кръгът започва отначало (повторения има само когато няма друг избор), като всеки въпрос се
повтаря най-рано след като са минали всички останали. Когато трябва да се избере част от група въпроси с
равен брой участия, изборът е равномерно разпръснат по целия тест (по един на всеки "участък" от реда във файла),
за да не се прескачат големи групи въпроси. Накрая редът се разбърква. Не е нужна отделна таблица - ползва
се историята в TestResult.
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


def _spread(candidates, k, rng):
    """k елемента от candidates (в реда на файла), по един на равни участъци със случайна позиция вътре в участъка."""
    m = len(candidates)
    if k >= m:
        return list(candidates)
    # участъци [j*m//k, (j+1)*m//k) са непресичащи се и непразни (m > k), затова изборите са различни
    return [candidates[rng.randrange(j * m // k, (j + 1) * m // k)] for j in range(k)]


def pick_questions(questions, n, counts=None, rng=random):
    """n въпроса от questions (списък от dict с 'id'): най-рядко виждани първи, равномерно покриващи теста, разбъркани.
    Без counts = равномерно разпръснат случаен подбор."""
    pool = list(questions)
    if len(pool) <= n:
        rng.shuffle(pool)
        return pool
    counts = counts or {}
    by_level = {}
    for q in pool:                                   # запазва реда от файла във всяко ниво
        by_level.setdefault(counts.get(str(q.get('id')), 0), []).append(q)
    chosen = []
    for level in sorted(by_level):
        need = n - len(chosen)
        if need <= 0:
            break
        chosen += _spread(by_level[level], need, rng)
    rng.shuffle(chosen)
    return chosen
