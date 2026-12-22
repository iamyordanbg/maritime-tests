"""Simulator size comes from plans.py by test level: Operational/Management/ETO = 60q/60min, Rating = 45q/45min."""
import json
import re
import pytest
from app.models.test import Test
from app.services.plans import SIMULATOR_BY_LEVEL, simulator_for, simulator_label, simulator_summary, simulator_summary_bg


def _bank(db, n, level="Operational Level"):
    qs = [{"id": i, "question": f"Q{i}", "options": [{"letter": "a", "text": "A", "isCorrect": True},
                                                     {"letter": "b", "text": "B", "isCorrect": False}]} for i in range(1, n + 1)]
    t = Test(title="Sim Bank", level=level, category="deck", is_demo=True, questions_json=json.dumps(qs))
    db.session.add(t); db.session.commit()
    return t


def _ids(html):
    m = re.search(r'questions: (\[.*?\]),\s*isFreePlanJs', html, re.S)
    return [q['id'] for q in json.loads(m.group(1))]


def test_config_per_level():
    assert simulator_for('Operational Level') == {'questions': 60, 'minutes': 60}
    assert simulator_for('Management Level') == {'questions': 60, 'minutes': 60}
    assert simulator_for('ETO') == {'questions': 60, 'minutes': 60}
    assert simulator_for('Rating Level') == {'questions': 45, 'minutes': 45}


def test_unknown_level_is_an_error_not_a_guess():
    for bad in (None, '', 'Master Level', 'rating level'):
        with pytest.raises(ValueError):
            simulator_for(bad)


def test_every_level_offered_in_admin_has_a_rule():
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[2] / 'app' / 'templates' / 'admin'
    offered = set()
    for f in ('tests.html', 'edit_test.html'):
        offered |= set(re.findall(r'<option[^>]*>\s*((?:Operational|Management|Rating) Level|ETO)\s*</option>', (root / f).read_text()))
    assert offered and offered <= set(SIMULATOR_BY_LEVEL)


@pytest.mark.parametrize('level', ['Operational Level', 'Management Level', 'Rating Level', 'ETO'])
def test_simulator_serves_level_number_random_subset(client, db, level):
    cfg = simulator_for(level)
    t = _bank(db, 200, level)
    try:
        a = _ids(client.get(f'/demo/test/{t.id}?mode=simulator').get_data(as_text=True))
        b = _ids(client.get(f'/demo/test/{t.id}?mode=simulator').get_data(as_text=True))
        assert len(a) == len(b) == cfg['questions'] and len(set(a)) == cfg['questions']
        assert a != b                                    # random pick + shuffled order
        html = client.get(f'/demo/test/{t.id}?mode=simulator').get_data(as_text=True)
        assert f"minutes: {cfg['minutes']}" in html and f"{cfg['minutes']:02d}:00" in html
    finally:
        db.session.delete(t); db.session.commit()


def test_small_bank_uses_all_questions(client, db):
    t = _bank(db, 20)
    try:
        assert len(_ids(client.get(f'/demo/test/{t.id}?mode=simulator').get_data(as_text=True))) == 20
    finally:
        db.session.delete(t); db.session.commit()


def test_menu_label_is_per_test_level(client, db):
    assert simulator_label('Rating Level') == '45 questions · 45 minutes'
    assert simulator_label('Management Level') == '60 questions · 60 minutes'
    t = _bank(db, 5, 'Rating Level')
    try:
        html = client.get('/demo').get_data(as_text=True)
        m = re.search(r'window\.DEMO_DATA = \{ tests: (\[.*?\]) \};', html, re.S)
        tests = json.loads(m.group(1))
        assert [x['simulator_label'] for x in tests if x['id'] == t.id] == ['45 questions · 45 minutes']
    finally:
        db.session.delete(t); db.session.commit()


def test_public_text_comes_from_config(client):
    s = simulator_summary()
    assert 'Rating: 45 questions in 45 minutes' in s and '60 questions in 60 minutes' in s
    assert simulator_summary_bg() in client.get('/').get_data(as_text=True).replace('&amp;', '&')


def test_simulator_header_counter_answered_classic_position_bg():
    """Classic layout: the header counter counts ANSWERED questions. BG tests (slim layout): it shows the question on the screen."""
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    js = (root / 'app/static/js/simulator.js').read_text()
    html = (root / 'app/templates/user/simulator.html').read_text()
    assert "isBgSim ? `${idx + 1} / ${totalQuestions}` : `${Object.keys(answers).length} / ${totalQuestions}`" in js
    assert "getElementById('qText').textContent = q.question" in js and "getElementById('qNumber').textContent" in js   # the question itself is still drawn
    assert "{{ _('Answered') }}" in html and "{{ _('Question') }}" not in html.split('id="questionCounter"')[0][-200:]
    assert html.count('id="questionCounter"') == 2 and '>0 / {{ questions|length }}<' in html       # classic header + BG header
    assert "allAnswered = Object.keys(answers).length >= answerableTotal" in js          # END EXAM rule untouched
