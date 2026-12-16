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
