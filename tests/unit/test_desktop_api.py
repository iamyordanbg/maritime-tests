"""Windows program API (routes/desktop_api.py, services/desktop.py): linking, licence, download, offline results."""
import base64
import json
from datetime import datetime, timedelta

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from werkzeug.security import generate_password_hash

from app.models.desktop_device import DesktopDevice, DesktopPairing, DesktopResult
from app.models.plan_grant import PlanGrant
from app.models.result import TestResult
from app.models.test import Test
from app.models.user import User
from app.services import desktop as svc

SEED = base64.b64encode(bytes(range(32))).decode()


HW = 'a' * 64          # the same computer in every link of this file; other computers: test_desktop_devices.py


def _questions():
    return [{'id': i, 'question': f'Q{i}', 'options': [
        {'letter': 'A', 'text': 'right', 'isCorrect': True},
        {'letter': 'B', 'text': 'wrong', 'isCorrect': False}]} for i in (1, 2, 3)]


@pytest.fixture
def world(app, db):
    app.config['DESKTOP_LICENSE_PRIVATE_KEY'] = SEED
    svc._exchange_tries.clear()
    user = User(name='Dsk', email='dsk@test.bg', password=generate_password_hash('x'), plan='basic', is_active=True,
                is_admin=False, email_verified=True)
    other = Test(title='Other', level='Operational Level', category='deck', is_demo=False, questions_json=json.dumps(_questions()))
    test = Test(title='Deck 1', level='Operational Level', category='deck', is_demo=False, questions_json=json.dumps(_questions()))
    db.session.add_all([user, test, other])
    db.session.commit()
    now = datetime.utcnow()
    grant = PlanGrant(user_id=user.id, plan='basic', quota=2, tests_used=0, library_test_id=test.id,
                      activated_at=now - timedelta(days=1), expires_at=now + timedelta(days=6))
    db.session.add(grant)
    db.session.commit()

    def link():
        code = svc.create_pairing(user)
        device, token = svc.pair_device(code, 'PC', HW)
        return device, {'Authorization': f'Bearer {token}'}

    yield dict(user=user, test=test, other=other, grant=grant, link=link, now=now)
    db.session.rollback()
    DesktopResult.query.delete()
    DesktopDevice.query.delete()
    DesktopPairing.query.delete()
    TestResult.query.delete()
    PlanGrant.query.delete()
    Test.query.delete()
    User.query.delete()
    db.session.commit()
    app.config['DESKTOP_LICENSE_PRIVATE_KEY'] = ''


def _item(world, client_id='c1', answers=None, **extra):
    base = {'client_id': client_id, 'test_id': world['test'].id, 'test_type': 'test', 'duration': 60,
            'answers': answers if answers is not None else {'1': 0, '2': 0, '3': 1}, 'question_ids': [],
            'taken_at': (datetime.utcnow() - timedelta(minutes=5)).strftime('%Y-%m-%dT%H:%M:%SZ')}
    base.update(extra)
    return base


# ---------------------------------------------------------------- linking

def test_pair_swaps_code_for_token_once(client, world):
    code = svc.create_pairing(world['user'])
    r = client.post('/api/desktop/pair', json={'code': code, 'label': 'CAPTAIN-PC', 'hw': HW})
    assert r.status_code == 200
    body = r.get_json()
    assert len(body['token']) >= 40 and body['licence_public_key']
    assert client.post('/api/desktop/pair', json={'code': code, 'label': 'CAPTAIN-PC', 'hw': HW}).status_code == 400   # works once


def test_code_is_stored_hashed_and_token_is_stored_hashed(client, world):
    code = svc.create_pairing(world['user'])
    assert code.replace('-', '') not in [p.code_hash for p in DesktopPairing.query.all()]
    _device, headers = world['link']()
    token = headers['Authorization'][7:]
    assert token not in [d.token_hash for d in DesktopDevice.query.all()]


def test_wrong_and_expired_codes_are_refused(client, world, db):
    assert client.post('/api/desktop/pair', json={'code': 'AAAA-AAAA', 'label': 'PC', 'hw': HW}).status_code == 400
    code = svc.create_pairing(world['user'])
    DesktopPairing.query.update({'expires_at': datetime.utcnow() - timedelta(seconds=1)})
    db.session.commit()
    assert client.post('/api/desktop/pair', json={'code': code, 'label': 'PC', 'hw': HW}).status_code == 400
    assert client.post('/api/desktop/pair', json={'label': 'PC', 'hw': HW}).status_code == 400
    assert client.post('/api/desktop/pair', json={'code': code}).status_code == 400


def test_linking_a_new_computer_ends_the_old_one(client, world):
    _d1, h1 = world['link']()
    assert client.get('/api/desktop/manifest', headers=h1).status_code == 200
    _d2, h2 = world['link']()
    assert client.get('/api/desktop/manifest', headers=h1).status_code == 401
    assert client.get('/api/desktop/manifest', headers=h2).status_code == 200


def test_too_many_attempts_are_braked(client, world):
    for _ in range(svc.EXCHANGE_MAX_TRIES):
        client.post('/api/desktop/pair', json={'code': 'AAAA-AAAA', 'label': 'PC', 'hw': HW})
    assert client.post('/api/desktop/pair', json={'code': 'AAAA-AAAA', 'label': 'PC', 'hw': HW}).status_code == 429


def test_codes_per_hour_are_limited(world):
    for _ in range(svc.PAIRING_MAX_PER_HOUR):
        svc.create_pairing(world['user'])
    with pytest.raises(svc.PairingLimit):
        svc.create_pairing(world['user'])


def test_a_new_code_cancels_the_previous_unused_one(client, world):
    first = svc.create_pairing(world['user'])
    svc.create_pairing(world['user'])
    assert client.post('/api/desktop/pair', json={'code': first, 'label': 'PC', 'hw': HW}).status_code == 400


def test_api_needs_a_valid_token(client, world):
    assert client.get('/api/desktop/manifest').status_code == 401
    assert client.get('/api/desktop/manifest', headers={'Authorization': 'Bearer nope'}).status_code == 401
    assert client.get('/api/desktop/tests/1').status_code == 401
    assert client.post('/api/desktop/results', json={'results': []}).status_code == 401


def test_unlink_stops_the_token(client, world):
    _d, h = world['link']()
    assert client.post('/api/desktop/unlink', headers=h).status_code == 200
    assert client.get('/api/desktop/manifest', headers=h).status_code == 401


def test_deleting_the_account_stops_the_program(client, world, db):
    from app.services.account_deletion import delete_account
    _d, h = world['link']()
    delete_account(world['user'])
    assert client.get('/api/desktop/manifest', headers=h).status_code == 401


def test_without_a_licence_key_the_api_says_not_configured(client, world, app):
    _d, h = world['link']()
    code = svc.create_pairing(world['user'])
    app.config['DESKTOP_LICENSE_PRIVATE_KEY'] = ''
    assert client.get('/api/desktop/manifest', headers=h).status_code == 503
    assert client.post('/api/desktop/pair', json={'code': code, 'label': 'PC', 'hw': HW}).status_code == 503
    app.config['DESKTOP_LICENSE_PRIVATE_KEY'] = 'not-base64!'
    assert client.get('/api/desktop/manifest', headers=h).status_code == 503


# ---------------------------------------------------------------- manifest and licence

def test_manifest_lists_the_chosen_test_with_a_valid_signature(client, world):
    _d, h = world['link']()
    body = client.get('/api/desktop/manifest', headers=h).get_json()
    assert [t['id'] for t in body['tests']] == [world['test'].id]
    t = body['tests'][0]
    assert (t['title'], t['attempts_left'], t['plan'], t['question_count']) == ('Deck 1', 2, 'basic', 3)
    assert t['simulator'] == {'questions': 60, 'minutes': 60}
    assert body['account'] == {'name': (world['user'].firstname or world['user'].name).strip(), 'email': (world['user'].email or '').strip()}      # for the greeting and the settings window only
    lic = body['licence']
    pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(client.post('/api/desktop/pair', json={'code': svc.create_pairing(world['user']), 'label': 'PC2', 'hw': HW}).get_json()['licence_public_key']))
    pub.verify(base64.b64decode(lic['signature']), lic['payload'].encode())       # raises when wrong
    signed = json.loads(lic['payload'])
    assert signed['tests'][0]['valid_until'] == t['valid_until'] and signed['user_id'] == world['user'].id


def test_a_tampered_licence_does_not_verify(client, world):
    _d, h = world['link']()
    lic = client.get('/api/desktop/manifest', headers=h).get_json()['licence']
    pub = Ed25519PrivateKey.from_private_bytes(base64.b64decode(SEED)).public_key()
    from cryptography.exceptions import InvalidSignature
    with pytest.raises(InvalidSignature):
        pub.verify(base64.b64decode(lic['signature']), lic['payload'].replace('"attempts_left":2', '"attempts_left":99').encode())


def test_free_or_expired_users_get_nothing(client, world, db):
    _d, h = world['link']()
    world['grant'].expires_at = datetime.utcnow() - timedelta(minutes=1)
    db.session.commit()
    assert client.get('/api/desktop/manifest', headers=h).get_json()['tests'] == []


def test_only_plans_with_offline_are_listed(client, world, monkeypatch):
    from app.services import plans
    _d, h = world['link']()
    monkeypatch.setitem(plans.PLANS['basic'], 'offline', False)
    assert client.get('/api/desktop/manifest', headers=h).get_json()['tests'] == []


def test_attempts_left_follows_the_real_counter(client, world):
    _d, h = world['link']()
    client.post('/api/desktop/results', headers=h, json={'results': [_item(world)]})
    assert client.get('/api/desktop/manifest', headers=h).get_json()['tests'][0]['attempts_left'] == 1


def test_version_changes_when_a_question_changes(client, world, db):
    _d, h = world['link']()
    before = client.get('/api/desktop/manifest', headers=h).get_json()['tests'][0]['version']
    qs = _questions(); qs[0]['options'][0]['text'] = 'fixed'
    world['test'].questions_json = json.dumps(qs)
    db.session.commit()
    assert client.get('/api/desktop/manifest', headers=h).get_json()['tests'][0]['version'] != before


def test_version_changes_when_the_administration_changes(client, world, db):
    """It decides how the simulator looks: a copy kept in the program with the old one has to be renewed."""
    _d, h = world['link']()
    version = lambda: client.get('/api/desktop/manifest', headers=h).get_json()['tests'][0]['version']
    before = version()
    world['test'].administration = 'BG'
    db.session.commit()
    assert version() != before


# ---------------------------------------------------------------- download

def test_download_has_the_questions_and_correct_answers(client, world):
    _d, h = world['link']()
    r = client.get(f"/api/desktop/tests/{world['test'].id}", headers=h)
    assert r.status_code == 200
    body = r.get_json()
    assert len(body['questions']) == 3 and body['questions'][0]['options'][0]['isCorrect'] is True
    assert body['version'] and body['simulator'] == {'questions': 60, 'minutes': 60}


def test_download_of_a_test_outside_the_plan_is_refused(client, world):
    _d, h = world['link']()
    assert client.get(f"/api/desktop/tests/{world['other'].id}", headers=h).status_code == 403
    assert client.get('/api/desktop/tests/99999', headers=h).status_code == 403


# ---------------------------------------------------------------- results

def test_results_are_scored_like_the_website_and_counted(client, world, db):
    from app.services.results import score_answers
    _d, h = world['link']()
    res = client.post('/api/desktop/results', headers=h, json={'results': [_item(world)]}).get_json()['results'][0]
    expected = score_answers(world['test'].get_questions(), {'1': 0, '2': 0, '3': 1}, 'test')
    assert res['status'] == 'saved' and (res['score'], res['total'], res['percent'], res['passed']) == expected
    row = db.session.get(TestResult, res['result_id'])
    assert row.user_id == world['user'].id and row.test_type == 'test' and row.user_seq == 1
    db.session.refresh(world['grant'])
    assert world['grant'].tests_used == 1


def test_a_retried_sync_does_not_duplicate(client, world):
    _d, h = world['link']()
    first = client.post('/api/desktop/results', headers=h, json={'results': [_item(world)]}).get_json()['results'][0]
    again = client.post('/api/desktop/results', headers=h, json={'results': [_item(world)]}).get_json()['results'][0]
    assert again['status'] == 'saved' and again['result_id'] == first['result_id']
    assert TestResult.query.filter_by(user_id=world['user'].id).count() == 1


def test_the_quota_of_the_plan_is_enforced_at_sync(client, world):
    _d, h = world['link']()
    out = client.post('/api/desktop/results', headers=h, json={'results': [_item(world, 'a'), _item(world, 'b'), _item(world, 'c')]}).get_json()['results']
    assert [r['status'] for r in out] == ['saved', 'saved', 'quota_exceeded']
    assert TestResult.query.filter_by(user_id=world['user'].id).count() == 2


def test_simulator_uses_the_simulator_pass_mark(client, world):
    _d, h = world['link']()
    res = client.post('/api/desktop/results', headers=h, json={'results': [_item(world, test_type='simulator', answers={'1': 0, '2': 0, '3': 0})]}).get_json()['results'][0]
    assert res['status'] == 'saved' and res['passed'] is True


def test_results_outside_the_grant_are_refused(client, world, db):
    _d, h = world['link']()
    world['grant'].activated_at = datetime.utcnow() - timedelta(days=3)
    world['grant'].expires_at = datetime.utcnow() - timedelta(days=1)
    db.session.commit()
    after = (datetime.utcnow() - timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M:%SZ')      # the plan had already ended
    before = (datetime.utcnow() - timedelta(days=5)).strftime('%Y-%m-%dT%H:%M:%SZ')      # the plan had not started yet
    out = client.post('/api/desktop/results', headers=h, json={'results': [
        _item(world, 'x', taken_at=after), _item(world, 'y', taken_at=before),
        _item(world, 'z', test_id=world['other'].id), _item(world, 'w', test_id=424242)]}).get_json()['results']
    assert [r['status'] for r in out] == ['no_access'] * 4
    assert TestResult.query.filter_by(user_id=world['user'].id).count() == 0


def test_a_result_made_before_the_plan_expired_is_still_accepted(client, world, db):
    _d, h = world['link']()
    world['grant'].expires_at = datetime.utcnow() - timedelta(hours=1)
    world['grant'].activated_at = datetime.utcnow() - timedelta(days=3)
    db.session.commit()
    taken = (datetime.utcnow() - timedelta(days=2)).strftime('%Y-%m-%dT%H:%M:%SZ')
    out = client.post('/api/desktop/results', headers=h, json={'results': [_item(world, taken_at=taken)]}).get_json()['results']
    assert out[0]['status'] == 'saved'


def test_malformed_items_are_marked_invalid(client, world):
    _d, h = world['link']()
    bad = [{'client_id': 'm1'}, _item(world, 'm2', test_type='unknown'), _item(world, 'm3', duration=-1),
           _item(world, 'm4', taken_at='yesterday'), _item(world, 'm5', answers={'1': 'x'}), 'junk']
    out = client.post('/api/desktop/results', headers=h, json={'results': bad}).get_json()['results']
    assert [r['status'] for r in out] == ['invalid'] * 6
    assert client.post('/api/desktop/results', headers=h, json={'results': 'x'}).status_code == 400
    assert client.post('/api/desktop/results', headers=h, json={'results': [{}] * (svc.MAX_RESULTS_PER_SYNC + 1)}).status_code == 400


def test_a_future_taken_at_is_cut_to_now(client, world, db):
    _d, h = world['link']()
    future = (datetime.utcnow() + timedelta(days=3)).strftime('%Y-%m-%dT%H:%M:%SZ')
    res = client.post('/api/desktop/results', headers=h, json={'results': [_item(world, taken_at=future)]}).get_json()['results'][0]
    assert res['status'] == 'saved'
    assert db.session.get(TestResult, res['result_id']).taken_at <= datetime.utcnow() + timedelta(seconds=5)


# ---------------------------------------------------------------- website page

def _login(client, user):
    with client.session_transaction() as s:
        s['user_id'] = user.id
        s['is_admin'] = False


def test_page_needs_login(client):
    assert client.get('/desktop').status_code == 302
    assert client.post('/desktop/code').status_code == 302


def test_page_shows_na_without_a_download_link_and_the_plan_names(client, world, app):
    app.config['DESKTOP_DOWNLOAD_URL'] = ''
    _login(client, world['user'])
    html = client.get('/desktop').get_data(as_text=True)
    assert 'id="dlNoDownload">N/A<' in html and 'dlNoDevice' not in html and 'dlHint' not in html
    assert 'id="dlNoDownloadMac">N/A<' in html                                      # no Mac installer yet: honest N/A, not an invented link
    app.config['DESKTOP_DOWNLOAD_URL'] = 'https://example.test/MARADTEST-Setup.exe'
    html = client.get('/desktop').get_data(as_text=True)
    assert 'https://example.test/MARADTEST-Setup.exe' in html
    app.config['DESKTOP_DOWNLOAD_URL'] = ''
    app.config['DESKTOP_DOWNLOAD_URL_MAC'] = 'https://example.test/MARADTEST.dmg'
    html = client.get('/desktop').get_data(as_text=True)
    assert 'https://example.test/MARADTEST.dmg' in html and 'dlNoDownloadMac' not in html
    app.config['DESKTOP_DOWNLOAD_URL_MAC'] = ''


def test_free_user_sees_the_plan_note(client, world, db):
    free = User(name='F', email='free-dsk@test.bg', password=generate_password_hash('x'), plan='free', is_active=False,
                is_admin=False, email_verified=True)
    db.session.add(free)
    db.session.commit()
    _login(client, free)
    html = client.get('/desktop').get_data(as_text=True)
    assert 'dlNoPlan' in html and 'Basic, Plus, Gold' in html and 'promo code' in html     # offline also comes with a promo code (Gold grants)


def test_page_code_and_disconnect(client, world):
    _login(client, world['user'])
    code = client.post('/desktop/code').get_json()['code']
    assert len(code) == svc.CODE_LENGTH == 20 and code.isalnum()                   # one long key opened by a link, nobody types it
    assert svc.PAIRING_MINUTES == 60
    device, _h = world['link']()
    assert f'dlDevice{device.id}' in client.get('/desktop').get_data(as_text=True)
    assert client.post(f'/desktop/devices/{device.id}/unlink').get_json() == {'ok': True}
    assert f'dlDevice{device.id}' not in client.get('/desktop').get_data(as_text=True)
    assert client.post(f'/desktop/devices/{device.id}/unlink').get_json() == {'ok': False}


def test_a_linked_computer_shows_the_qr_of_the_phone_app_and_only_the_moves(client, world, app):
    _login(client, world['user'])
    html = client.get('/desktop/popup').get_data(as_text=True)
    assert 'dlAppQr' not in html and 'dlMovesLeft' not in html and 'id="dlConnect">' in html          # nothing linked: Connect
    world['link']()
    html = client.get('/desktop/popup').get_data(as_text=True)
    assert 'id="dlAppQr"' in html and 'data:image/png;base64,' in html and 'id="dlConnect" hidden' in html
    assert 'Moves left in this plan:' in html and 'If you disconnect, you can connect one more time.' in html and 'desktopAskUnlink' in html
    assert 'dlRenew' not in html and 'loses access' not in html
    page = client.get('/desktop').get_data(as_text=True)
    assert page.count('id="dlUnlinkModal"') == 1 and 'Do you really want to disconnect?' in page
    phone = {'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Mobile/15E148 Safari/604.1'}
    assert 'dlAppQr' not in client.get('/desktop', headers=phone).get_data(as_text=True)          # a phone cannot scan its own screen


def test_the_permanent_address_of_the_qr_leads_to_the_store_of_the_phone(client, app):
    iphone, android = {'User-Agent': 'Mozilla/5.0 (iPhone) Mobile'}, {'User-Agent': 'Mozilla/5.0 (Linux; Android 14)'}
    assert client.get('/app', headers=iphone).headers['Location'] == '/desktop'                       # no app yet
    app.config['MOBILE_APP_URL_IOS'], app.config['MOBILE_APP_URL_ANDROID'] = 'https://example.test/ios', 'https://example.test/android'
    try:
        assert client.get('/app', headers=iphone).headers['Location'] == 'https://example.test/ios'
        assert client.get('/app', headers=android).headers['Location'] == 'https://example.test/android'
        assert client.get('/app').headers['Location'] == '/desktop'
    finally:
        app.config['MOBILE_APP_URL_IOS'] = app.config['MOBILE_APP_URL_ANDROID'] = ''


def test_a_user_cannot_disconnect_someone_elses_computer(client, world, db):
    device, h = world['link']()
    stranger = User(name='S', email='s-dsk@test.bg', password=generate_password_hash('x'), plan='free', is_active=False,
                    is_admin=False, email_verified=True)
    db.session.add(stranger)
    db.session.commit()
    _login(client, stranger)
    assert client.post(f'/desktop/devices/{device.id}/unlink').get_json() == {'ok': False}
    assert client.get('/api/desktop/manifest', headers=h).status_code == 200


def test_the_page_has_a_bulgarian_text_for_every_phrase():
    import re
    from app.services.i18n_bg import BG
    html = ''.join(open(f'app/templates/user/{n}.html', encoding='utf-8').read() for n in ('desktop', '_desktop_body', '_desktop_unlink_modal'))
    missing = [t for t in re.findall(r"_\('((?:[^'\\]|\\.)*)'", html) if t not in BG]
    assert missing == []


def test_connect_step_has_no_account_code_and_phone_gets_the_phone_version(client, world, app):
    _login(client, world['user'])
    html = client.get('/desktop').get_data(as_text=True)
    assert 'dlAccountCode' not in html and 'Account code' not in html and 'Код на акаунта' not in html
    assert 'id="dlGetCode"' in html and 'id="dlQr"' in html and 'id="dlQrImg"' in html     # a computer: Connect + the QR place
    assert 'data-open-app="1"' in html and 'id="dlKey"' in html
    phone = {'User-Agent': 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36'}
    html = client.get('/desktop', headers=phone).get_data(as_text=True)
    assert 'id="dlNoAndroid">N/A<' in html and 'id="dlNoIos">N/A<' in html            # no phone app yet: honest N/A
    assert 'dlNoDownload"' not in html and 'dlNoDownloadMac' not in html
    assert 'id="dlGetCode"' in html and 'id="dlKey"' in html and 'dlQrImg' not in html      # a phone: Connect + the key, no QR (it cannot scan its own screen)
    assert 'data-open-app="0"' in html
    app.config['MOBILE_APP_URL_ANDROID'] = 'https://example.test/app.apk'
    html = client.get('/desktop', headers=phone).get_data(as_text=True)
    assert 'https://example.test/app.apk' in html and 'dlNoAndroid' not in html
    app.config['MOBILE_APP_URL_ANDROID'] = ''


def test_code_endpoint_returns_the_key_and_a_qr_of_its_link(client, world):
    _login(client, world['user'])
    j = client.post('/desktop/code').get_json()
    assert j['minutes'] == 60 and j['qr'].startswith('data:image/png;base64,') and len(j['code']) == 20
    import base64
    assert base64.b64decode(j['qr'].split(',', 1)[1])[:4] == b'\x89PNG'


def test_popup_serves_the_page_content_without_the_page_and_the_menu_opens_it(client, world):
    assert client.get('/desktop/popup').status_code == 302                            # not signed in
    _login(client, world['user'])
    part = client.get('/desktop/popup').get_data(as_text=True)
    assert 'id="desktopPage"' in part and 'id="dlGetCode"' in part and 'id="dlQrImg"' in part
    assert '<html' not in part and 'id="mainContent"' not in part                      # only the content
    page = client.get('/desktop').get_data(as_text=True)
    assert 'id="desktopPage"' in page and page.count('id="dlGetCode"') == 1            # the page and the popup never both have the ids
    assert 'data-popup-url="/desktop/popup"' in page and '[["openDesktopPopup"]' in page   # the account menu opens the popup (the link stays a normal link for a phone)
    assert 'js/desktop-popup.js' in page and 'js/desktop-link.js' in page and 'css/desktop-link.css' in page


def _forget_session(client):
    with client.session_transaction() as s:
        s.clear()


def test_the_program_window_is_signed_in_to_the_website_until_it_is_unlinked(client, world, db):
    device, headers = world['link']()
    _forget_session(client)
    assert client.get('/dashboard').status_code == 302
    assert client.post('/api/desktop/session', headers=headers).get_json() == {'ok': True}
    assert client.get('/dashboard').status_code == 200
    world['user'].session_token = 'someone signed in with a browser'      # a browser login does not end the program's window
    db.session.commit()
    assert client.get('/history').status_code == 200
    svc.revoke_device(world['user'], device.id)
    assert client.get('/history').status_code == 302
    assert client.post('/api/desktop/session', headers=headers).status_code == 401
    _forget_session(client)


def test_admin_account_gets_no_window_session(client, world, db):
    _, headers = world['link']()
    _forget_session(client)
    world['user'].is_admin = True
    db.session.commit()
    assert client.post('/api/desktop/session', headers=headers).status_code == 403


def test_sign_out_of_all_devices_unlinks_the_program(client, world):
    _, headers = world['link']()
    with client.session_transaction() as s:          # a browser: the program itself has no account settings
        s['user_id'] = world['user'].id
    assert client.post('/settings/sign-out-all').get_json() == {'success': True}
    assert client.get('/api/desktop/manifest', headers=headers).status_code == 401


def test_direct_entry_goes_to_the_library_but_a_click_inside_the_program_does_not(client, world, db):
    _, headers = world['link']()
    world['grant'].library_test_id = None
    db.session.commit()
    client.post('/api/desktop/session', headers=headers)
    none = {'Sec-Fetch-Site': 'none'}
    assert client.get('/dashboard', headers=none).headers['Location'].endswith('/library')
    assert client.get('/dashboard', headers={**none, 'X-Maradtest-Nav': 'inside'}).status_code == 200
    _forget_session(client)


def test_site_files_are_the_live_templates_and_statics_without_the_admin_panel(client, world):
    import hashlib
    _, headers = world['link']()
    assert client.get('/api/desktop/site/manifest').status_code == 401
    files = {f['path']: f for f in client.get('/api/desktop/site/manifest', headers=headers).get_json()['files']}
    for need in ('templates/user/test.html', 'templates/user/simulator.html', 'templates/layouts/base.html', 'static/js/test.js', 'static/css/output.css'):
        got = client.get('/api/desktop/site/file/' + need, headers=headers)
        assert hashlib.sha256(got.data).hexdigest() == files[need]['sha256']
    assert not [p for p in files if 'admin' in p]
    for bad in ('templates/admin/users.html', 'templates/../../config.py', 'static/../models/user.py', 'config.py', 'templates/'):
        assert client.get('/api/desktop/site/file/' + bad, headers=headers).status_code == 404


def test_offline_context_has_the_dashboard_and_the_solved_tests(client, world):
    _, headers = world['link']()
    client.post('/api/desktop/results', headers=headers, json={'results': [_item(world)]})
    ctx = client.get('/api/desktop/site/context', headers=headers).get_json()
    card = ctx['dashboard']['all_cards'][0]
    assert (card['tests_remaining'], card['tests_quota']) == (1, 2)
    row = ctx['results'][0]
    assert row['percent'] == {'$float': '66.7'} and row['answers'] == {'1': 0, '2': 0, '3': 1} and row['test']['title'] == 'Deck 1'
    assert ctx['urls']['tests.view_result'] == '/result/<int:result_id>'
    assert 'password' not in json.dumps(ctx['user'])


def test_a_result_the_website_already_saved_is_not_saved_twice(client, world, db):
    _, headers = world['link']()
    client.post('/api/desktop/session', headers=headers)
    client.post(f"/test/{world['test'].id}/submit", json={'answers': {'1': 0, '2': 0, '3': 1}, 'question_ids': [1, 2, 3], 'test_type': 'test', 'duration': 5})
    item = _item(world, taken_at=svc.iso(datetime.utcnow()))
    row = client.post('/api/desktop/results', headers=headers, json={'results': [item]}).get_json()['results'][0]
    assert row['status'] == 'saved' and TestResult.query.count() == 1
    _forget_session(client)


def test_all_mistakes_solved_offline_follow_the_rules_of_the_website(client, world):
    _, headers = world['link']()
    out = client.post('/api/desktop/results', headers=headers, json={'results': [_item(world, test_type='all_mistakes')]}).get_json()['results']
    assert out[0]['status'] == 'no_access'          # Basic does not include All Mistakes and nothing extra was bought
    assert TestResult.query.count() == 0


def test_the_program_has_no_payments_and_shows_only_its_own_tests(client, world, db):
    _, headers = world['link']()
    client.post('/api/desktop/session', headers=headers)
    for path in ('/billing/plans', '/billing/checkout/plus', '/activate', '/desktop', f"/all-mistakes/{world['test'].id}/unlock"):
        assert client.get(path).headers['Location'].endswith('/dashboard'), path
    assert client.post('/settings/password', headers={'X-Requested-With': 'XMLHttpRequest'}).status_code == 403
    page = client.get('/dashboard').get_data(as_text=True)
    assert 'css/program.css' in page and 'program-refresh' in page and 'plansModal' not in page
    other = Test(title='Deck other', level='Operational Level', category='deck', is_demo=False, questions_json=world['test'].questions_json)
    db.session.add(other)
    db.session.commit()
    assert '"has_unassigned_plan_grant": false' in client.get('/library').get_data(as_text=True)          # what the Library shows: test_desktop_scope.py
    world['grant'].library_test_id = None            # the plan waits for its test: then everything can be chosen
    db.session.commit()
    assert '"has_unassigned_plan_grant": true' in client.get('/library').get_data(as_text=True)
    _forget_session(client)


def test_a_browser_keeps_payments_and_never_loads_the_look_of_the_program(client, world):
    with client.session_transaction() as s:
        s.clear()
        s['user_id'] = world['user'].id
    page = client.get('/dashboard').get_data(as_text=True)
    assert 'css/program.css' not in page and 'program-refresh' not in page and 'plansModal' in page
    _forget_session(client)
