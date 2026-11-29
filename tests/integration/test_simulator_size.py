"""Simulator = SIMULATOR['questions'] randomly chosen, shuffled questions in SIMULATOR['minutes'] minutes (plans.py)."""
import json
import re
from app.models.test import Test
from app.services.plans import SIMULATOR


def _bank(db, n):
    qs = [{"id": i, "question": f"Q{i}", "options": [{"letter": "a", "text": "A", "isCorrect": True},
                                                     {"letter": "b", "text": "B", "isCorrect": False}]} for i in range(1, n + 1)]
    t = Test(title="Sim Bank", level="Operational Level", category="deck", is_demo=True, questions_json=json.dumps(qs))
    db.session.add(t); db.session.commit()
    return t


def _ids(html):
    m = re.search(r'questions: (\[.*?\]),\s*isFreePlanJs', html, re.S)
    return [q['id'] for q in json.loads(m.group(1))]


def test_config_is_60_60():
    assert SIMULATOR == {'questions': 60, 'minutes': 60}


def test_simulator_serves_configured_number_random_subset(client, db):
    t = _bank(db, 200)
    try:
        a = _ids(client.get(f'/demo/test/{t.id}?mode=simulator').get_data(as_text=True))
        b = _ids(client.get(f'/demo/test/{t.id}?mode=simulator').get_data(as_text=True))
        assert len(a) == len(b) == SIMULATOR['questions'] and len(set(a)) == SIMULATOR['questions']
        assert a != b                                    # random pick + shuffled order
        html = client.get(f'/demo/test/{t.id}?mode=simulator').get_data(as_text=True)
        assert f"minutes: {SIMULATOR['minutes']}" in html and f"{SIMULATOR['minutes']}:00" in html
    finally:
        db.session.delete(t); db.session.commit()


def test_small_bank_uses_all_questions(client, db):
    t = _bank(db, 20)
    try:
        assert len(_ids(client.get(f'/demo/test/{t.id}?mode=simulator').get_data(as_text=True))) == 20
    finally:
        db.session.delete(t); db.session.commit()


def test_texts_come_from_config(client):
    n = SIMULATOR['questions']
    assert f"{n}-question Exam Simulator" in client.get('/').get_data(as_text=True)
    assert f"{n} questions · {SIMULATOR['minutes']} minutes" in client.get('/demo').get_data(as_text=True)
