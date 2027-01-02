"""The rules "one account = one computer" (services/desktop_devices.py): moves, blocked computers, admin, renewing by phone."""
import json
from datetime import datetime, timedelta

import pytest

from app.models.desktop_device import DesktopDevice, DesktopMoveGrant
from app.models.plan_grant import PlanGrant
from app.models.signal import Signal
from app.models.user import User
from app.services import desktop as svc
from app.services import desktop_devices as rules
from app.services.plans import DESKTOP_RULES
from tests.unit.test_desktop_api import world  # noqa: F401  (fixture)

A, B, C = 'a' * 64, 'b' * 64, 'c' * 64


@pytest.fixture(autouse=True)
def clean(app, db):
    yield
    db.session.rollback()
    DesktopMoveGrant.query.delete()
    Signal.query.delete()
    db.session.commit()


def _pair(client, world, hw, label='PC', **extra):
    svc._exchange_tries.clear()
    from app.models.desktop_device import DesktopPairing
    DesktopPairing.query.delete()
    return client.post('/api/desktop/pair', json={'code': svc.create_pairing(world['user']), 'label': label, 'hw': hw, **extra})


def _auth(r):
    return {'Authorization': f"Bearer {r.get_json()['token']}"}


def test_the_program_must_say_which_computer_it_is(client, world):
    for bad in (None, '', 'x', 'A' * 64, 5):
        r = _pair(client, world, bad)
        assert (r.status_code, r.get_json()['error']) == (400, 'update_required')


def test_same_computer_again_is_not_a_move(client, world):
    first = _pair(client, world, A)
    again = _pair(client, world, A)
    assert again.status_code == 200 and rules.moves(world['user'])['left'] == 1
    r = client.get('/api/desktop/manifest', headers=_auth(first))
    assert (r.status_code, r.get_json()['error']) == (401, 'unauthorized')          # replaced by itself, not locked
    assert client.get('/api/desktop/manifest', headers=_auth(again)).status_code == 200


def test_move_asks_blocks_the_old_one_and_the_next_needs_an_admin(client, world, db):
    old = _pair(client, world, A, 'OLD')
    r = _pair(client, world, B, 'NEW')
    assert r.status_code == 409 and r.get_json() == {'error': 'confirm_move', 'label': 'OLD', 'left': 1}
    assert client.get('/api/desktop/manifest', headers=_auth(old)).status_code == 200
    new = _pair(client, world, B, 'NEW', confirm=True)
    assert new.status_code == 200 and client.get('/api/desktop/manifest', headers=_auth(new)).status_code == 200
    # the "broken" one is used again: locked, the admin sees it, once
    for path in ('/api/desktop/manifest', '/api/desktop/site/manifest'):
        assert client.get(path, headers=_auth(old)).get_json()['error'] == 'blocked'
    signals = Signal.query.all()
    assert len(signals) == 1 and 'OLD' in signals[0].message and signals[0].user_id is None and signals[0].user_email == 'dsk@test.bg'
    assert client.get('/api/desktop/manifest', headers=_auth(new)).status_code == 200
    # it cannot come back, a third one is refused, also with confirm
    assert _pair(client, world, A, confirm=True).get_json()['error'] == 'device_blocked'
    assert _pair(client, world, C, confirm=True).get_json()['error'] == 'move_limit'
    # one more from the admin
    assert rules.allow_one_more_move(world['user'], 1) == {'used': 1, 'allowed': 2, 'left': 1}
    assert _pair(client, world, C, confirm=True).status_code == 200
    assert _pair(client, world, A, confirm=True).get_json()['error'] == 'device_blocked'


def test_logging_out_first_is_still_a_move(client, world):
    a = _pair(client, world, A)
    client.post('/api/desktop/unlink', json={}, headers=_auth(a))
    assert _pair(client, world, B).get_json()['error'] == 'confirm_move'


def test_a_new_plan_gives_a_new_move(client, world, db):
    _pair(client, world, A)
    _pair(client, world, B, confirm=True)
    DesktopDevice.query.update({'created_at': datetime.utcnow() - timedelta(hours=2)})
    assert rules.moves(world['user'])['left'] == 0
    now = datetime.utcnow()
    db.session.add(PlanGrant(user_id=world['user'].id, plan='basic', quota=2, tests_used=0, library_test_id=world['test'].id, activated_at=now - timedelta(hours=1), expires_at=now + timedelta(days=6)))
    db.session.commit()
    assert rules.moves(world['user'])['left'] == 1


def test_the_block_is_for_the_account_not_for_the_machine(client, world, db):
    _pair(client, world, A)
    _pair(client, world, B, confirm=True)
    buyer = User(name='Buyer', email='buyer@test.bg', password='x', plan='basic', is_active=True, is_admin=False, email_verified=True)
    db.session.add(buyer)
    db.session.commit()
    assert rules.judge(buyer, A) == ('first', None)


def test_licence_says_until_when_it_works_without_asking(client, world):
    r = client.get('/api/desktop/manifest', headers=_auth(_pair(client, world, A))).get_json()
    lic = json.loads(r['licence']['payload'])
    days = datetime.strptime(lic['check_by'], '%Y-%m-%dT%H:%M:%SZ') - datetime.strptime(lic['issued_at'], '%Y-%m-%dT%H:%M:%SZ')
    assert days.days == DESKTOP_RULES['check_days'] == lic['check_days'] == 30 and lic['warn_days'] == 10


def _login(client, user):
    with client.session_transaction() as s:
        s['user_id'] = user.id


def test_renew_by_phone_only_for_the_linked_computer(client, world):
    user = world['user']
    assert rules.renew_reply(user, 'ABCDEFGH') == (None, 'no_device')
    a = _pair(client, world, A)
    secret_a = client.get('/api/desktop/manifest', headers=_auth(a)).get_json()['renew_secret']
    reply, why = rules.renew_reply(user, 'abcd-efgh')
    assert why is None and reply == rules.reply_for(secret_a, 'ABCDEFGH') and len(reply) == 10
    assert rules.renew_reply(user, 'ABC')[1] == 'bad_code'
    b = _pair(client, world, B, confirm=True)
    client.get('/api/desktop/manifest', headers=_auth(b))
    assert rules.renew_reply(user, 'ABCDEFGH')[0] != rules.reply_for(secret_a, 'ABCDEFGH')          # useless for the locked one
    world['grant'].expires_at = datetime.utcnow() - timedelta(days=1)
    assert rules.renew_reply(user, 'ABCDEFGH')[1] == 'no_plan'


def test_renew_route_needs_a_login(client, world):
    assert client.post('/desktop/renew', json={'code': 'ABCDEFGH'}).status_code in (302, 401)


def test_admin_button_is_only_for_admins(client, world, db):
    uid = world['user'].id
    _login(client, world['user'])
    assert client.post(f'/admin/users/{uid}/desktop-move').status_code in (302, 401, 403)
    assert DesktopMoveGrant.query.count() == 0


def test_old_table_gets_the_new_columns(tmp_path):
    from types import SimpleNamespace
    from sqlalchemy import create_engine, inspect, text
    from app.services.desktop_schema import COLUMNS, migrate_desktop_device
    engine = create_engine(f'sqlite:///{tmp_path}/old.db')
    with engine.begin() as c:
        c.execute(text('CREATE TABLE desktop_device (id INTEGER PRIMARY KEY, user_id INTEGER, label VARCHAR(80))'))
        c.execute(text("INSERT INTO desktop_device VALUES (1, 1, 'PC')"))
    for _ in range(2):
        migrate_desktop_device(None, SimpleNamespace(engine=engine), inspect(engine))
    assert set(COLUMNS) <= {c['name'] for c in inspect(engine).get_columns('desktop_device')}
    with engine.begin() as c:
        assert c.execute(text('SELECT kind, moved_in, blocked_at FROM desktop_device')).first() == ('pc', 0, None)
