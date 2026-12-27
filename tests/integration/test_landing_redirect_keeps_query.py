"""The landing popups are opened by the address (?demo-limit=, ?login=, ?register=, ?replaced=): the redirect from / to /en
(visitor who chose English, or a visitor from outside Bulgaria) must not drop those parameters, or the popup never opens."""
import pytest

pytestmark = pytest.mark.real_first_visit_lang      # the real first-visit language logic, not the English forced for other tests

US_IP, BG_IP = '8.8.8.8', '93.123.0.5'


def test_english_redirect_keeps_the_query(client):
    client.set_cookie('landing_lang', 'en')
    r = client.get('/?demo-limit=10')
    assert r.status_code == 302 and r.headers['Location'].endswith('/en?demo-limit=10')
    r = client.get('/?replaced=1&ip=1.2.3.4')
    assert r.headers['Location'].endswith('/en?replaced=1&ip=1.2.3.4')
    assert client.get('/?login=1').headers['Location'].endswith('/en?login=1')
    assert client.get('/?register=1').headers['Location'].endswith('/en?register=1')


def test_foreign_visitor_redirect_keeps_the_query(client):
    r = client.get('/?demo-limit=10', headers={'X-Forwarded-For': US_IP})
    assert r.status_code == 302 and r.headers['Location'].endswith('/en?demo-limit=10')


def test_no_query_no_trailing_question_mark(client):
    client.set_cookie('landing_lang', 'en')
    assert client.get('/').headers['Location'].endswith('/en')


def test_bulgarian_visitor_stays_on_the_bulgarian_landing(client):
    assert client.get('/?demo-limit=10', headers={'X-Forwarded-For': BG_IP}).status_code == 200
    client.set_cookie('landing_lang', 'bg')
    assert client.get('/?demo-limit=10', headers={'X-Forwarded-For': US_IP}).status_code == 200
