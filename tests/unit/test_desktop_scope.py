"""The program shows only the plans, codes and results that work without internet; the website shows everything (services/desktop_scope.py)."""
import json
from datetime import datetime, timedelta

import pytest

from app.models.promo_grant import PromoGrant
from app.models.result import TestResult
from app.models.test import Test
from tests.unit.test_desktop_api import _questions, world  # noqa: F401  (fixture)


@pytest.fixture
def two_codes(world, db):
    """A code with offline solving (test A) and one without (test B); the plan of the fixture is removed."""
    user, now = world['user'], datetime.utcnow()
    db.session.delete(world['grant'])
    a, b = (Test(title=t, level='Operational Level', category='deck', is_demo=False, questions_json=json.dumps(_questions()), question_count=3) for t in ('OFFLINE-A', 'ONLINE-B'))
    db.session.add_all([a, b])
    db.session.commit()
    for code, test, offline in (('PA', a, True), ('PB', b, False)):
        db.session.add(PromoGrant(user_id=user.id, promo_code=code, quota=10, test_ids=json.dumps([test.id]), department='deck', offline=offline, all_mistakes=True,
                                  activated_at=now - timedelta(days=2), expires_at=now + timedelta(days=20)))
        db.session.add(TestResult(user_id=user.id, test_id=test.id, score=3, total=3, percent=100, passed=True, answers_json='{}', test_type='test', taken_at=now - timedelta(days=1)))
    db.session.commit()
    yield world, a, b
    db.session.rollback()
    TestResult.query.delete()
    PromoGrant.query.delete()
    db.session.commit()


def _open(client, world, program):
    _device, auth = world['link']()
    if program:
        assert client.post('/api/desktop/session', headers=auth).status_code == 200
    else:
        with client.session_transaction() as s:
            s['user_id'] = world['user'].id
    return auth


@pytest.mark.parametrize('program', [True, False])
def test_pages(client, two_codes, program):
    world, a, b = two_codes
    _open(client, world, program)
    nav = {'X-Maradtest-Nav': 'inside', 'Referer': 'http://localhost/library'}
    for path in ('/dashboard', '/history', '/all-mistakes', '/api/history'):
        text = client.get(path, headers=nav).get_data(as_text=True)
        assert 'OFFLINE-A' in text, path
        assert ('ONLINE-B' in text) is (not program), path


def test_data_for_offline(client, two_codes):
    world, a, b = two_codes
    auth = _open(client, world, True)
    ctx = client.get('/api/desktop/site/context', headers=auth).get_data(as_text=True)
    data = json.loads(ctx)
    assert {'OFFLINE-A', 'ONLINE-B'} <= {t['title'] for t in data.pop('library_names')}          # only the names, for the search
    ctx = json.dumps(data)
    assert 'OFFLINE-A' in ctx and 'ONLINE-B' not in ctx
    assert data['dashboard']['total_tests'] == 1 and len(data['results']) == 1
    assert [t['title'] for t in client.get('/api/desktop/manifest', headers=auth).get_json()['tests']] == ['OFFLINE-A']


def test_a_result_that_an_offline_code_covers_too_stays(client, two_codes, db):
    from app.services.desktop_scope import ProgramScope
    world, a, b = two_codes
    result = TestResult.query.filter_by(test_id=b.id).one()
    assert not ProgramScope(world['user']).shows_result(result)
    PromoGrant.query.filter_by(promo_code='PA').one().test_ids = json.dumps([a.id, b.id])
    db.session.commit()
    assert ProgramScope(world['user']).shows_result(result)


def test_only_a_code_without_offline(client, two_codes, db):
    world, a, b = two_codes
    PromoGrant.query.filter_by(promo_code='PA').delete()
    db.session.commit()
    _open(client, world, True)
    page = client.get('/dashboard', headers={'X-Maradtest-Nav': 'inside'}).get_data(as_text=True)
    assert 'ONLINE-B' not in page and ('without internet' in page or 'без интернет' in page)


def _library(client):
    import re
    page = client.get('/library', headers={'X-Maradtest-Nav': 'inside'}).get_data(as_text=True)
    return page, json.loads(re.search(r'window\.TESTS = (.*);', page).group(1)), json.loads(re.search(r'window\.LIB = (.*);', page).group(1))


def test_library_has_every_name_and_only_the_own_tests_open(client, two_codes):
    world, a, b = two_codes
    _open(client, world, True)
    page, tests, lib = _library(client)
    by_id = {t['id']: t for t in tests}
    assert {a.id, b.id, world['other'].id} <= set(by_id)
    assert lib['program'] and lib['selected_test_ids'] == [a.id] and not lib['has_unassigned_plan_grant']
    assert by_id[a.id]['question_count'] == 3 and by_id[b.id]['question_count'] is None
    assert 'id="notChosenModal"' in page
    assert [t['question_count'] for t in client.get('/library/search?q=ONLINE').get_json()] == [None]


def test_library_of_the_website_is_the_same_as_before(client, two_codes):
    world, a, b = two_codes
    _open(client, world, False)
    page, tests, lib = _library(client)
    assert 'program' not in lib and all(t['question_count'] is not None for t in tests) and 'notChosenModal' not in page
    assert set(lib['selected_test_ids']) == {a.id, b.id}


@pytest.mark.parametrize('program', [True, False])
def test_usage(client, two_codes, program):
    world, a, b = two_codes
    _open(client, world, program)
    cards = client.get('/api/my-usage').get_json()['cards']
    assert len(cards) == (1 if program else 2)
    assert [c['test_names'] for c in cards] == ([[]] if program else [['OFFLINE-A'], ['ONLINE-B']])
    assert all(c['quota'] and c['expires_at'] and c['subscription_code'] for c in cards)


@pytest.mark.parametrize('program', [True, False])
def test_name_of_the_test_on_its_kind_while_solving(client, two_codes, program):
    world, a, b = two_codes
    _open(client, world, program)
    for path in (f'/test/{a.id}', f'/test/{a.id}?shuffle=true', f'/test/{a.id}/simulator'):
        page = client.get(path, headers={'X-Maradtest-Nav': 'inside'}).get_data(as_text=True)
        assert ('data-test-name="OFFLINE-A"' in page) is program, path
