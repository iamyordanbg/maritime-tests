"""Незавършен тест: прозорецът „Продължи / Започни отначало“, редът на Начало."""
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from app.models.result import TestResult

ROOT = Path(__file__).resolve().parents[2] / 'app'


def _read(path):
    return (ROOT / path).read_text(encoding='utf-8')


def test_window_and_script_are_on_both_solving_pages_but_not_in_the_demo():
    for page in ('test', 'simulator'):
        assert "{% if not is_demo %}{% include 'user/_resume_modal.html' %}{% endif %}" in _read(f'templates/user/{page}.html')
    modal = _read('templates/user/_resume_modal.html')
    assert 'auth-panel narrow center' in modal and 'js/test-progress.js' in modal


def test_home_has_the_row():
    html = _read('templates/user/dashboard.html')
    assert 'id="unfinishedTests" hidden' in html and 'js/unfinished-tests.js' in html
    assert '#unfinishedList { display: flex; flex-direction: column; gap: 10px; }' in _read('static/css/app-pages.css')          # separate cards


def test_the_button_of_the_test_goes_on_from_there(client, db, solver):
    """The website: the button comes already filled with the page; the row above the tests is only for the program and for the mistakes of one test."""
    user, test = solver
    home = client.get('/dashboard').get_data(as_text=True)
    assert 'shuffle=true' not in home and 'is-started' not in home and 'window.UNFINISHED = [];' in home          # the order of the questions is a setting inside the test
    for tail in ('', '/simulator'):
        assert re.search(rf'<a href="/test/{test.id}{re.escape(tail)}" class="dash-action-btn', home), tail

    def go_on(kind, answers):
        assert client.post(f'/test-progress?test={test.id}&type={kind}', json={'question_ids': [1, 2, 3, 4, 5], 'answers': answers}).get_json()['ok']
        return client.get('/dashboard').get_data(as_text=True)
    started = lambda html: re.findall(r'<a href="([^"]+)" class="dash-action-btn [\w-]+ is-started" style="--done: ([\d.]+)%".*?<span>(\d/\d)</span></a>', html)
    at = f'/test/{test.id}'
    assert started(go_on('test', {'1': 0})) == [(at, '20.0', '1/5')]
    assert started(go_on('mix', {'1': 0, '2': 1})) == [(at + '?shuffle=true', '40.0', '2/5')]          # the one that was left last
    html = go_on('simulator', {'1': 0, '2': 1, '3': 1})
    assert started(html) == [(at + '?shuffle=true', '40.0', '2/5'), (at + '/simulator', '60.0', '3/5')] and 'Continue: Mix' in html and 'Continue: Simulator, 3/5' in html


def test_pages_come_whole_and_nothing_moves_after_that(client, solver, db):
    """Home, All Mistakes, History: the icons are in the style sheet, the last results are in the page, the browser does not keep an old copy of the buttons."""
    user, test = solver
    db.session.add(TestResult(user_id=user.id, test_id=test.id, test_type='test', score=5, total=5, percent=100, passed=True, answers_json='{}'))
    db.session.commit()
    for path, limit in (('/dashboard', 1), ('/history', 20), ('/all-mistakes', None), ('/library', None)):
        res = client.get(path)
        html = res.get_data(as_text=True)
        assert 'css/fonts.css' in html and 'cdnjs.cloudflare.com/ajax/libs/font-awesome' not in html and 'js/icons-first.js' in html, path
        assert '<link rel="expect" href="#pageReady" blocking="render">' in html and html.count('id="pageReady"') == 1, path
        assert html.count('js/unread-kept.js') == 1, path
        if limit:
            assert f'data-limit="{limit}"' in html and 'window.FIRST_RESULTS = {' in html and 'id="historyLoadingSpinner"' not in html, path
        if limit != 20 and path != '/library':
            assert res.headers['Cache-Control'] == 'no-store', path
    fonts = _read('static/css/fonts.css')
    assert fonts.count('url(data:font/woff2;base64,') == 4 and '.fa-graduation-cap' in fonts
    assert 'transition: all' not in _read('static/css/dashboard.css').split('.dash-action-btn {')[1].split('}')[0]


def test_cards_have_no_level_and_the_tests_left_say_how_many_are_solved(client, basic_user):
    """Home, All Mistakes and the demo: no level of the test; beside the name only 'left/quota', the label (js/tips.js) says how many are solved."""
    with client.session_transaction() as s:
        s['user_id'] = basic_user.id
    html = client.get('/dashboard').get_data(as_text=True)
    left, quota = map(int, re.search(r'class="dash-tests-count[^>]*><b>(\d+)</b>/(\d+)</span>', html).groups())
    assert html.count('class="dash-tests-count') == 1 and f'data-tip-below="Solved {quota - left} of {quota} tests, {left} left"' in html
    assert ' Level</' not in html.split('id="tests"')[1].split('historyList')[0]
    assert 'test.level' not in _read('templates/user/_dash_testcard.html') + _read('templates/user/_all_mistakes_card.html')
    assert "' · '+r.level" not in _read('static/js/demo.js')


QS = json.dumps([{'id': i, 'question': f'Q{i}', 'options': [{'letter': x, 'text': x, 'isCorrect': x == 'A'} for x in 'AB']} for i in range(1, 6)])


@pytest.fixture
def solver(client, db, basic_user):
    from app.models.plan_grant import PlanGrant
    from app.models.test import Test
    from app.models.test_progress import TestProgress
    test = db.session.get(Test, PlanGrant.query.filter_by(user_id=basic_user.id).first().library_test_id)
    test.questions_json = QS
    db.session.commit()
    client.post('/login', data={'email': basic_user.email, 'password': 'Test123'}, headers={'X-Requested-With': 'XMLHttpRequest'})
    yield basic_user, test
    db.session.rollback()
    TestProgress.query.delete()
    TestResult.query.filter_by(user_id=basic_user.id).delete()
    db.session.commit()


def test_kept_in_the_account_and_goes_on_with_the_same_order(client, solver):
    user, test = solver
    at = f'/test-progress?test={test.id}&type=mix'
    assert client.get(at).get_json() is None and client.get('/test-progress').get_json() == []
    body = {'question_ids': [4, 2, 5, 1, 3, 99], 'answers': {'4': 1, '2': 0, '99': 0, '5': 7, '1': 'x'}, 'at': 1, 'seconds': 33, 'shuffled': True}
    assert client.post(at, json=body).get_json() == {'ok': True}
    kept = client.get(at).get_json()
    assert (kept['question_ids'], kept['answers'], kept['at'], kept['seconds'], kept['shuffled']) == ([4, 2, 5, 1, 3], {'4': 1, '2': 0}, 1, 33, True)
    assert [(p['type'], p['title']) for p in client.get('/test-progress').get_json()] == [('mix', test.title)]
    page = client.get(f'/test/{test.id}?shuffle=true&resume=1').get_data(as_text=True)
    assert [page.index(f'Q{n}') for n in (4, 2, 5, 1, 3)] == sorted(page.index(f'Q{n}') for n in (4, 2, 5, 1, 3))
    client.post(at, json=body | {'answers': {'4': 0}})          # one row for each kind
    assert client.get(at).get_json()['answers'] == {'4': 0} and len(client.get('/test-progress?every=1').get_json()) == 1


def test_finished_or_started_again_is_gone(client, solver):
    user, test = solver
    for kind in ('mix', 'simulator'):
        client.post(f'/test-progress?test={test.id}&type={kind}', json={'question_ids': [1, 2], 'answers': {'1': 0}})
    client.post(f'/test/{test.id}/submit', json={'answers': {'1': 0, '2': 0}, 'test_type': 'mix', 'question_ids': [1, 2], 'duration': 5})
    assert [p['type'] for p in client.get('/test-progress').get_json()] == ['simulator']
    assert client.delete(f'/test-progress?test={test.id}&type=simulator').get_json() == {'ok': True}
    assert client.get('/test-progress').get_json() == []


def test_bad_requests_keep_nothing(client, solver, db):
    user, test = solver
    good = {'question_ids': [1], 'answers': {'1': 0}}
    for where, body in ((f'test={test.id}&type=other', good), (f'test={test.id + 999}&type=mix', good), (f'test={test.id}&type=mix', {}), (f'test={test.id}&type=mix', []),
                        (f'test={test.id}&type=mix', {'question_ids': [1], 'answers': {}})):
        assert client.post('/test-progress?' + where, json=body).get_json() == {'ok': False}, where
    assert client.post(f'/test-progress?test={test.id}&type=mix', data=b'x' * 200_001, content_type='application/json').status_code == 413
    client.get('/logout')
    assert client.get('/test-progress').status_code in (302, 401)


def test_a_result_from_the_program_removes_only_what_was_saved_before_it(app, db, solver):
    from app.models.test_progress import TestProgress
    from app.services.test_progress import drop
    user, test = solver
    now = datetime.utcnow()
    db.session.add(TestProgress(user_id=user.id, test_id=test.id, type='test', question_ids_json='[1]', answers_json='{"1": 0}', saved_at=now))
    db.session.commit()
    drop(user.id, test.id, 'test', until=now - timedelta(hours=1))
    assert TestProgress.query.count() == 1
    drop(user.id, test.id, 'test', until=now)
    assert TestProgress.query.count() == 0
