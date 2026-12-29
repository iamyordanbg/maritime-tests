"""The review of a solved test (/result/<id>) is for plans above Free: a Free user gets the shared popup instead (History page),
and /result/<id> sends a Free user back to History with the popup. Paid users and admins open the review as before."""
import json
from datetime import datetime
from pathlib import Path

import pytest

from app.models.result import TestResult

AJAX = {'X-Requested-With': 'XMLHttpRequest'}
ROOT = Path(__file__).resolve().parents[2]
QS = json.dumps([{'id': 1, 'question': 'Q', 'options': [{'text': 'a', 'isCorrect': True}, {'text': 'b', 'isCorrect': False}]}])


def _result(db, user, test, **kw):
    r = TestResult(user_id=user.id, test_id=test.id, score=1, total=1, percent=100, passed=True, answers_json='{"1": 0}',
                   question_ids_json='[1]', test_type='simulator', taken_at=datetime.utcnow(), **kw)
    db.session.add(r)
    db.session.commit()
    return r


def test_free_user_is_sent_back_to_history_with_the_popup(client, db, free_user, regular_test):
    regular_test.questions_json = QS
    r = _result(db, free_user, regular_test)
    client.post('/login', data={'email': 'free@test.bg', 'password': 'Test123'}, headers=AJAX)
    res = client.get(f'/result/{r.id}')
    assert res.status_code == 302 and res.headers['Location'].endswith('/history?review_locked=1')
    db.session.delete(r)
    db.session.commit()


def test_paid_user_still_opens_the_review(client, db, basic_user):
    from app.models.plan_grant import PlanGrant
    from app.models.test import Test
    tid = PlanGrant.query.filter_by(user_id=basic_user.id).first().library_test_id
    test = Test.query.get(tid)
    test.questions_json = QS
    r = _result(db, basic_user, test)
    client.post('/login', data={'email': 'basic@test.bg', 'password': 'Test123'}, headers=AJAX)
    assert client.get(f'/result/{r.id}').status_code == 200
    html = client.get('/history').get_data(as_text=True)
    assert 'id="historyList"' in html and 'data-review-locked' not in html          # a paid plan: the rows open the review
    assert r.id in [i['result_id'] for i in client.get('/api/history?offset=0&limit=5').get_json()['items']]
    db.session.delete(r)
    db.session.commit()


def test_history_has_the_shared_popup_in_english(client, db, free_user):
    client.post('/login', data={'email': 'free@test.bg', 'password': 'Test123'}, headers=AJAX)
    html = client.get('/history').get_data(as_text=True)
    box = html.split('id="reviewLockedModal"')[1].split('</div>\n</div>')[0]
    assert 'auth-overlay' in html.split('id="reviewLockedModal"')[1][:60] and 'auth-panel narrow center' in box and 'dn-icon' not in box
    assert 'subscription higher than Free' in box and 'View plans' in box


def test_history_js_opens_the_popup_for_the_redirect_and_cleans_the_address():
    js = (ROOT / 'app/static/js/history.js').read_text(encoding='utf-8')
    assert "get('review_locked') === '1'" in js and 'history.replaceState' in js and 'function openReviewLocked' in js


def test_free_users_review_link_opens_the_popup_in_place(client, db, free_user, regular_test):
    regular_test.questions_json = QS
    free_user.library_test_id, free_user.library_selected_at = regular_test.id, datetime.utcnow()
    r = _result(db, free_user, regular_test)
    client.post('/login', data={'email': 'free@test.bg', 'password': 'Test123'}, headers=AJAX)
    html = client.get('/history').get_data(as_text=True)
    assert r.id in [i['result_id'] for i in client.get('/api/history?offset=0&limit=5').get_json()['items']], 'the Free user\'s solved simulator must be listed'
    assert 'data-review-locked' in html and 'openReviewLocked()' in (ROOT / 'app/static/js/result-list.js').read_text(encoding='utf-8')
    db.session.delete(r)
    db.session.commit()
