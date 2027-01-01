"""A test split into parts on Home (services/test_split.py) and the order of the questions as a setting inside the test."""
import json
import re
from datetime import datetime, timedelta

import pytest
from werkzeug.security import generate_password_hash

from app.models.plan_grant import PlanGrant
from app.models.result import TestResult
from app.models.test import Test
from app.models.test_progress import TestProgress
from app.models.test_split import TestSplit
from app.models.user import User
from app.services import test_split as svc
from app.services.all_mistakes import unlock_progress
from app.services.readiness import scale_of

COUNT = 122          # 4 parts: 31, 31, 30, 30


def questions(count):
    return json.dumps([{'id': i, 'question': f'Q{i}.', 'options': [{'letter': x, 'text': x, 'isCorrect': x == 'A'} for x in 'AB']} for i in range(1, count + 1)])


@pytest.fixture
def home(client, db):
    user = User(name='Split', email='split@test.bg', password=generate_password_hash('Test123'), plan='free', is_active=True, is_admin=False, email_verified=True)
    big = Test(title='Big one', level='Operational Level', category='engine', is_demo=False, questions_json=questions(COUNT), question_count=COUNT)
    small = Test(title='Small one', level='Operational Level', category='engine', is_demo=False, questions_json=questions(100), question_count=100)
    db.session.add_all([user, big, small])
    db.session.commit()
    now = datetime.utcnow()
    grant = PlanGrant(user_id=user.id, plan='basic', quota=100, by_department=True, department='engine', test_ids=json.dumps([big.id, small.id]),
                      activated_at=now - timedelta(days=1), expires_at=now + timedelta(days=30))
    db.session.add(grant)
    db.session.commit()
    client.post('/login', data={'email': user.email, 'password': 'Test123'}, headers={'X-Requested-With': 'XMLHttpRequest'})

    class Home:
        def fresh(self):
            for name in [n for n in vars(user) if n.startswith('_cached_')]:
                delattr(user, name)

        def get(self, path='/dashboard'):
            self.fresh()
            return client.get(path)

        def html(self, path='/dashboard'):
            return self.get(path).get_data(as_text=True)

        def split(self, parts, test=None):
            self.fresh()
            return client.post(f'/test/{(test or big).id}/split', json={'parts': parts})

        def solve(self, part, parts, wrong=0, **more):
            """Opens the part and sends its answers, as js/test.js does."""
            page = self.html(f'/test/{big.id}?part={part}')
            ids = asked(page)
            round_ = int(re.search(r'partRound: (\d+)', page).group(1))
            self.fresh()
            return client.post(f'/test/{big.id}/submit', json={'answers': {str(i): int(n < wrong) for n, i in enumerate(ids)}, 'question_ids': ids, 'duration': 5,
                                                              'test_type': f'part_{part}_{parts}', 'part_round': round_} | more).get_json()

        def scale(self):
            return scale_of(TestResult.query.filter_by(user_id=user.id, test_id=big.id).order_by(TestResult.taken_at.desc()).all())

        def solved(self):
            return svc.of_tests(user.id, [big])[big.id]['solved']
    h = Home()
    h.client, h.user, h.big, h.small, h.grant = client, user, big, small, grant
    yield h
    db.session.rollback()
    for M in (TestProgress, TestSplit, TestResult, PlanGrant):
        M.query.filter_by(user_id=user.id).delete()
    for x in (big, small, user):
        db.session.delete(x)
    db.session.commit()


def asked(html):
    return [q['id'] for q in json.loads(re.search(r'allQuestions: (.*),\n', html).group(1))]


@pytest.mark.parametrize('total', [101, 122, 770, 3001])
@pytest.mark.parametrize('parts', list(svc.PARTS))
def test_every_question_is_in_exactly_one_part(total, parts):
    got = [svc.questions_of(list(range(total)), p, parts) for p in range(1, parts + 1)]
    assert sum(got, []) == list(range(total)) and max(map(len, got)) - min(map(len, got)) <= 1 and len(got[0]) == -(-total // parts)


def test_kinds():
    assert svc.read_kind('part_1_8') == (1, 8) and svc.read_kind('part_8_8') == (8, 8) and svc.label_of('part_2_4') == 'Part 2/4'
    assert [svc.read_kind(k) for k in ('part_5_4', 'part_0_4', 'part_1_9', 'part_1_1', 'test', '', None, 'part_1_4x')] == [None] * 8


def test_card_has_the_wheel_two_buttons_and_only_for_a_big_test(home):
    html = home.html()
    assert re.findall(r'class="dash-split-btn" data-test-id="(\d+)" data-total="(\d+)" data-range="([\d-]+)"', html) == [(str(home.big.id), str(COUNT), '2-8')]
    assert 'dash-parts' not in html and 'is-asleep' not in html and 'fa-shuffle' not in html.split('id="tests"')[1].split('historyList')[0]
    assert home.split(4, home.small).status_code == 400 and home.split(1).status_code == 400 and home.split(9).status_code == 400 and home.split('4').status_code == 400
    home.grant.quota = None
    assert home.html().count('fa-infinity') == 2


def test_split_puts_the_parts_and_the_whole_test_sleeps(home):
    got = home.split(4).get_json()
    assert got['ok'] and re.findall(r'>(\d/\d)</a>', got['html']) == ['1/4', '2/4', '3/4', '4/4']
    assert '4 <i>×</i> 31</span>' in got['html'] and 'wholeTest' in got['html']          # 122 questions: the bigger parts have 31
    html = home.html()
    assert 'dash-split-btn is-split' in html and html.count('class="dash-part"') == 4
    assert re.search(rf'href="/test/{home.big.id}" class="dash-action-btn blue is-asleep" tabindex="-1" aria-disabled="true"', html)
    assert f'href="/test/{home.small.id}" class="dash-action-btn blue"' in html and f'href="/test/{home.big.id}/simulator" class="dash-action-btn dash-sim-active"' in html
    page = home.html(f'/test/{home.big.id}?part=2')
    assert asked(page) == list(range(32, 63)) and '<span class="rr-qnum">#32</span>' in page and "testType: 'part_2_4'" in page and 'TEST 2/4' in page
    assert home.split(None).get_json()['html'] == ''
    html = home.html()
    assert 'is-asleep' not in html and 'dash-parts' not in html and 'data-parts="4"' in html
    assert home.get(f'/test/{home.big.id}?part=2').status_code == 302          # not split now


def test_solved_part_is_pale_and_the_scale_waits_for_all(home):
    home.split(2)
    assert home.get(f'/test/{home.big.id}?part=3').status_code == 302 and home.get(f'/test/{home.big.id}?part=0').status_code == 302
    first = home.solve(1, 2, wrong=0)
    assert first['percent'] == 100 and home.solved() == [1] and home.scale() is None
    html = home.html()
    assert html.count('dash-part is-solved') == 1 and f'href="/test/{home.big.id}?part=1"' not in html and home.get(f'/test/{home.big.id}?part=1').status_code == 302
    assert unlock_progress(home.user.id, home.big.id, None)[0] == 0
    home.solve(2, 2, wrong=61)
    assert home.solved() == [] and home.scale()['percent'] == 50          # 61 of 122: one run of the whole test
    assert unlock_progress(home.user.id, home.big.id, None)[0] == 1
    assert home.html().count('class="dash-part"') == 2          # bright again
    home.solve(1, 2, wrong=1)
    assert home.solved() == [1] and home.scale()['percent'] == 50          # the next round has not finished
    history = home.client.get('/api/history').get_json()['items']
    assert [i['test_type'] for i in history] == ['Part 1/2', 'Part 2/2', 'Part 1/2']
    assert '97</b>/100' in home.html()          # every solved part is one solve


def test_seen_answers_in_one_part_take_the_round_out_of_the_scale(home):
    home.split(2)
    home.solve(1, 2, revealed=True)
    home.solve(2, 2)
    assert home.solved() == [] and home.scale() is None


def test_same_division_goes_on_and_another_one_starts_again(home):
    home.split(3)
    home.solve(2, 3, wrong=3)
    at = f'/test-progress?test={home.big.id}&type=part_1_3'
    home.fresh()
    assert home.client.post(at, json={'question_ids': [1, 2, 3], 'answers': {'1': 0}}).get_json()['ok']
    home.split(None)
    assert 'data-solved="2"' in home.html()
    home.split(3)
    assert home.solved() == [2] and home.client.get(at).get_json()['answers'] == {'1': 0}
    assert asked(home.html(f'/test/{home.big.id}?part=1&resume=1')) == [1, 2, 3]
    home.split(4)
    assert home.solved() == [] and home.client.get(at).get_json() is None
    home.split(3)
    assert home.solved() == []          # the old round does not come back
    for p in (1, 2, 3):
        home.solve(p, 3)
    assert home.scale()['percent'] == 100 and len(svc.finished_rounds(TestResult.query.filter_by(user_id=home.user.id).all())) == 1


def test_part_opened_before_another_choice_stays_in_its_round(home):
    home.split(2)
    page = home.html(f'/test/{home.big.id}?part=1')
    home.split(3)
    home.fresh()
    ids = asked(page)
    home.client.post(f'/test/{home.big.id}/submit', json={'answers': {str(i): 0 for i in ids}, 'question_ids': ids, 'test_type': 'part_1_2', 'part_round': 1})
    assert home.solved() == [] and TestResult.query.filter_by(user_id=home.user.id).one().part_round == 1


def test_no_plan_no_split(client, home, db):
    home.grant.expires_at = datetime.utcnow() - timedelta(days=1)
    db.session.commit()
    assert home.split(4).status_code == 403 and 'dash-split-btn' not in home.html()
    assert TestSplit.query.filter_by(user_id=home.user.id).count() == 0


def test_order_of_the_questions_is_a_setting_of_the_test(home):
    page = home.html(f'/test/{home.small.id}')
    assert page.count('data-pref-btn="test_order"') == 2 and 'js/question-order.js' in page and asked(page) == list(range(1, 101))
    home.client.post('/api/test-preferences', json={'test_order': 'nonsense'})
    assert home.client.get('/api/test-preferences').get_json()['test_order'] == 'order'
    home.client.post('/api/test-preferences', json={'test_order': 'mix'})
    page = home.html(f'/test/{home.small.id}')
    assert asked(page) != list(range(1, 101)) and sorted(asked(page)) == list(range(1, 101)) and "testType: 'test'" in page
    assert re.findall(r'rr-qnum">#(\d+)</span> Q(\d+)\.', page) == [(str(i), str(i)) for i in asked(page)[:12]]          # the number goes with the question
    home.split(4)
    part = asked(home.html(f'/test/{home.big.id}?part=4'))
    assert part != sorted(part) and sorted(part) == list(range(93, 123))
    assert 'data-pref-btn="test_order"' not in home.html(f'/test/{home.small.id}?shuffle=true')          # Mix of the Library: always shuffled
    home.client.post('/api/test-preferences', json={'reset': True})
    assert home.client.get('/api/test-preferences').get_json()['test_order'] == 'order'


def test_the_program_keeps_its_three_buttons(home):
    from flask import current_app, render_template
    with current_app.test_request_context('/dashboard'):
        from app.services.dashboard_stats import compute_dashboard_view_data
        home.fresh()
        data = compute_dashboard_view_data(home.user)
        data.pop('refreshed')
        html = render_template('user/dashboard.html', **data, library_refreshed=False, in_program=True)
    assert 'dash-split-btn' not in html and html.count('shuffle=true') == 2 and 'dash-testrow-actions two' not in html
