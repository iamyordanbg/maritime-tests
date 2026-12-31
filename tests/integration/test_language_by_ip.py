"""Първо посещение без избран език: IP от България -> български, от друга държава -> английски (services/geo_lang.py)."""
import pytest

from app.services.geo_lang import country_of

pytestmark = pytest.mark.real_first_visit_lang      # истинският първоначален език (български), не английският от другите тестове

BG_IP, US_IP = '93.123.0.5', '8.8.8.8'


def _get(client, path, ip, ua=''):
    return client.get(path, headers={'X-Forwarded-For': ip, 'User-Agent': ua})


def test_country_lookup_is_offline_and_honest_about_unknown():
    assert country_of(BG_IP) == 'BG' and country_of(US_IP) == 'US'
    assert country_of('127.0.0.1') is None and country_of('') is None and country_of('not-an-ip') is None


def test_login_page_follows_the_ip_country(client):
    assert '<html lang="bg"' in _get(client, '/login', BG_IP).get_data(as_text=True)
    assert '<html lang="en"' in _get(client, '/login', US_IP).get_data(as_text=True)


def test_unknown_ip_keeps_the_default_language(client):
    assert '<html lang="bg"' in _get(client, '/login', '127.0.0.1').get_data(as_text=True)


def test_the_visitors_own_choice_always_wins(client):
    client.set_cookie('landing_lang', 'bg')
    assert '<html lang="bg"' in _get(client, '/login', US_IP).get_data(as_text=True)
    assert _get(client, '/', US_IP).status_code == 200                      # chose Bulgarian: no redirect to /en
    client.set_cookie('landing_lang', 'en')
    assert '<html lang="en"' in _get(client, '/login', BG_IP).get_data(as_text=True)


def test_landing_sends_foreign_visitors_to_english_but_not_bulgarians_or_search_engines(client):
    assert _get(client, '/', US_IP).headers['Location'].endswith('/en')
    assert _get(client, '/', BG_IP).status_code == 200
    assert _get(client, '/', US_IP, 'Mozilla/5.0 (compatible; Googlebot/2.1)').status_code == 200


V6_BG, V6_US, FASTLY = '2a01:5a8:30b:8f9::1', '2001:4860:4860::8888', '167.82.173.48'


def test_new_addresses_ipv6_are_placed_too(client):
    assert country_of(V6_BG) == 'BG' and country_of(V6_US) == 'US'
    assert _get(client, '/', V6_BG).status_code == 200 and _get(client, '/', V6_US).status_code == 302


def test_from_bulgaria_the_english_address_opens_the_bulgarian_page_unless_chosen(client):
    assert _get(client, '/en?login=1', BG_IP).headers['Location'].endswith('/?login=1')
    assert _get(client, '/en', US_IP).status_code == 200
    assert _get(client, '/en', BG_IP, 'Mozilla/5.0 (compatible; Googlebot/2.1)').status_code == 200          # both versions stay in Google
    client.set_cookie('landing_lang', 'en')
    assert _get(client, '/en', BG_IP).status_code == 200


def test_an_address_of_the_hosting_is_not_the_visitor(client):
    def ask(**headers):
        return client.get('/', headers={k.replace('_', '-'): v for k, v in headers.items()})
    assert ask(X_Forwarded_For=FASTLY, X_Real_IP=FASTLY).status_code == 200                       # nobody known: the default, the browser is asked
    assert ask(X_Forwarded_For=f'{BG_IP}, {FASTLY}').status_code == 200
    assert ask(X_Forwarded_For=FASTLY, Fastly_Client_IP=US_IP).status_code == 302
    assert ask(X_Forwarded_For=f'10.0.0.1, {US_IP}').status_code == 302


def test_the_browser_is_asked_only_when_the_address_does_not_say_bulgaria(client):
    def asked(ip, ua='', path='/login'):
        return 'js/first-lang.js' in _get(client, path, ip, ua).get_data(as_text=True)
    assert asked(FASTLY) and asked(US_IP) and not asked(BG_IP) and not asked(FASTLY, 'Googlebot/2.1')
    client.set_cookie('first_lang', 'bg')                                                          # it answered: Europe/Sofia
    assert not asked(FASTLY) and _get(client, '/', US_IP).status_code == 200
    client.set_cookie('first_lang', 'en')
    assert not asked(FASTLY) and _get(client, '/', FASTLY).headers['Location'].endswith('/en')
    client.set_cookie('landing_lang', 'bg')                                                        # the choice of the visitor wins
    assert _get(client, '/', FASTLY).status_code == 200
