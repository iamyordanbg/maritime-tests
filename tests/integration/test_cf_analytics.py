"""Cloudflare Web Analytics loader: only with CF_BEACON_TOKEN, never for a signed-in admin, no inline script."""
import pytest

TOKEN = 'test-token-123'
PAGES = ['/', '/demo', '/privacy', '/terms', '/cookies']


@pytest.fixture
def beacon_token(app):
    app.config['CF_BEACON_TOKEN'] = TOKEN
    yield TOKEN
    app.config['CF_BEACON_TOKEN'] = ''


@pytest.mark.parametrize('url', PAGES)
def test_loader_is_added_with_the_token(client, beacon_token, url):
    html = client.get(url, follow_redirects=True).get_data(as_text=True)
    assert f'data-token="{TOKEN}"' in html and 'js/cf-analytics.js' in html
    assert 'cloudflareinsights' not in html          # the beacon address lives only in the .js file


@pytest.mark.parametrize('url', PAGES)
def test_nothing_without_the_variable(client, url):
    html = client.get(url, follow_redirects=True).get_data(as_text=True)
    assert 'cf-analytics' not in html


def test_signed_in_admin_is_not_counted(client, beacon_token):
    with client.session_transaction() as s:
        s['is_admin'] = True
        s['user_id'] = 0
    assert 'cf-analytics' not in client.get('/demo').get_data(as_text=True)


def test_loader_builds_the_cloudflare_script():
    js = open('app/static/js/cf-analytics.js', encoding='utf-8').read()
    assert 'static.cloudflareinsights.com/beacon.min.js' in js and 'data-cf-beacon' in js and "type = 'module'" in js
