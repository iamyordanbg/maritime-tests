"""SEO: robots.txt, sitemap.xml, per-page meta, public test/position pages, noindex for private pages, demo deep link."""
import json
import re

import pytest

from app.extensions import db as _db
from app.models.test import Test
from app.services import seo


@pytest.fixture
def seo_tests(db):
    q = json.dumps([{'id': 1, 'question': 'Q', 'options': [{'text': 'A', 'isCorrect': True}]}])
    a = Test(title='A-II-2 - Masters and Chief mates on ships 500 GT or more – F2-Cargo BG', category='deck', level='Management Level',
             tonnage='over_500', question_count=1, questions_json=q)
    b = Test(title='Deck Ratings Basics', category='deck', level='Support Level', tonnage='up_to_500', question_count=1, questions_json=q)
    c = Test(title='No tonnage', category='deck', level='Management Level', question_count=1, questions_json=q)
    db.session.add_all([a, b, c])
    db.session.commit()
    yield a, b, c
    for t in (a, b, c):
        db.session.delete(t)
    db.session.commit()


def test_positions_follow_the_demo_js():
    js = open('app/static/js/demo.js', encoding='utf-8').read()
    for cat, const in (('deck', 'RANKS'), ('engine', 'ENGINE_RANKS')):
        block = re.search(r'const %s = \[(.*?)\n\];' % const, js, re.S).group(1)
        demo_ids = [m for m in re.findall(r"\{id:'(\w+)'", block)]
        mine = [p[0] for p in seo.POSITIONS[cat] if p[0] != 'ratings']
        assert demo_ids == mine
    level_map = dict(re.findall(r"(\w+):'(\w+)'", re.search(r'const rankLevelMap = \{(.*?)\};', js).group(1)))
    for cat in seo.POSITIONS:
        for pid, _n, lvl in seo.POSITIONS[cat]:
            if pid != 'ratings':
                assert level_map[pid] == lvl


def test_robots_blocks_everything_outside_production(client, monkeypatch):
    monkeypatch.delenv('RAILWAY_ENVIRONMENT_NAME', raising=False)
    assert 'Disallow: /\n' in client.get('/robots.txt').get_data(as_text=True)


def test_robots_in_production_points_to_sitemap_and_hides_private(client, monkeypatch):
    monkeypatch.setenv('RAILWAY_ENVIRONMENT_NAME', 'production')
    body = client.get('/robots.txt').get_data(as_text=True)
    assert 'Sitemap:' in body and 'Disallow: /admin' in body and 'Disallow: /\n' not in body


def test_sitemap_lists_every_test_with_questions_even_without_tonnage(client, seo_tests):
    a, b, c = seo_tests
    xml = client.get('/sitemap.xml').get_data(as_text=True)
    assert seo.test_path(a) in xml and seo.test_path(b) in xml and seo.test_path(c) in xml
    assert '/positions/deck-master-over-500' in xml and '/positions/deck-chief-over-500' in xml and '/positions/deck-ratings-up-to-500' in xml


def test_test_page_has_exact_title_meta_and_demo_button(client, seo_tests):
    a = seo_tests[0]
    r = client.get(seo.test_path(a))
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert f'<h1 class="seo-h1">{a.title}</h1>' in html
    assert '<meta name="description"' in html and 'rel="canonical"' in html and 'og:title' in html and 'application/ld+json' in html
    assert f'href="/demo?test={a.id}"' in html
    assert '/positions/deck-master-over-500' in html and 'Captain / Master' in html


def test_test_page_wrong_slug_redirects_and_unknown_is_404(client, seo_tests):
    a = seo_tests[0]
    assert client.get(f'/tests/{a.id}-wrong').status_code == 301
    assert client.get('/tests/999999-x').status_code == 404


def test_position_page(client, seo_tests):
    r = client.get('/positions/deck-master-over-500')
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and seo_tests[0].title in html
    assert 'href="/demo?category=deck&amp;position=master&amp;tonnage=over_500"' in html or 'href="/demo?category=deck&position=master&tonnage=over_500"' in html
    assert client.get('/positions/deck-master-up-to-500').status_code == 404      # no tests there
    assert client.get('/positions/deck-nobody-over-500').status_code == 404


def test_position_page_is_the_demo_card_in_bulgarian(client, seo_tests):
    client.set_cookie('landing_lang', 'bg')
    html = client.get('/positions/deck-master-over-500').get_data(as_text=True)
    assert '<div class="rank-title">Капитан над 500 БТ</div>' in html and 'class="rank-card open seo-rank"' in html and html.count('class="stripe"') == 4 and 'class="epaulette"' in html
    assert 'Captain · Management Level' in html and 'Тестове за Капитан' in html and 'Налични тестове' in html and '>Load<' in html
    assert '<h1 class="seo-h1">Тестове за Капитан над 500 БТ</h1>' in html
    assert 'Морска администрация' in html and 'Палубна команда · над 500 БТ · ' in html and '<html lang="bg"' in html


def test_position_page_in_english_follows_the_language_cookie(client, seo_tests):
    client.set_cookie('landing_lang', 'en')
    html = client.get('/positions/deck-master-over-500').get_data(as_text=True)
    assert 'Captain / Master exam tests' in html and 'Available tests' in html and '500 GT or more' in html
    assert '<div class="rank-title">Captain / Master 500 GT or more</div>' in html
    assert '<p class="seo-text seo-intro">Bulgarian Maritime Administration exam questions</p>' in html


def test_position_texts_fit_search_result_limits():
    for lang in ('bg', 'en'):
        for cat in seo.POSITIONS:
            for pid, name, _l in seo.POSITIONS[cat]:
                for ton in seo.TONNAGE_LABELS_BG:
                    t = seo.position_texts(lang, name, cat, ton, 12, pid)
                    assert len(t['title']) <= 60 and len(t['description']) <= 155, (lang, name, ton, t['title'], len(t['description']))


def test_card_data_follows_the_demo_js():
    js = open('app/static/js/demo.js', encoding='utf-8').read()
    for cat, const in (('deck', 'RANKS'), ('engine', 'ENGINE_RANKS')):
        block = re.search(r'const %s = \[(.*?)\n\];' % const, js, re.S).group(1)
        for pid, en, level, stripes in re.findall(r"\{id:'(\w+)',bg:'[^']*',en:'([^']*)',level:'([^']*)',stripes:(\d)", block):
            assert seo.CARD[(cat, pid)] == (int(stripes), en + (' · ' + level if level else ''))


def test_landing_footer_has_no_position_links(client, seo_tests):
    for url in ('/', '/en'):
        html = client.get(url).get_data(as_text=True)
        assert 'f-positions' not in html and 'href="/positions/' not in html


def test_private_pages_are_noindex_public_are_not_in_production(client, monkeypatch, seo_tests):
    monkeypatch.setenv('RAILWAY_ENVIRONMENT_NAME', 'production')
    assert 'noindex' not in client.get('/').headers.get('X-Robots-Tag', '')
    assert 'noindex' not in client.get(seo.test_path(seo_tests[0])).headers.get('X-Robots-Tag', '')
    assert 'noindex' in client.get('/login').headers.get('X-Robots-Tag', '')
    assert 'noindex' in client.get('/dashboard').headers.get('X-Robots-Tag', '')


def test_previews_are_noindex_everywhere(client, monkeypatch):
    monkeypatch.setenv('RAILWAY_ENVIRONMENT_NAME', 'pr-20')
    assert 'noindex' in client.get('/').headers.get('X-Robots-Tag', '')


def test_landing_and_demo_have_own_title_and_meta(client):
    for path in ('/', '/demo'):
        html = client.get(path).get_data(as_text=True)
        assert '<meta name="description"' in html and 'rel="canonical"' in html and 'twitter:card' in html


def test_demo_js_handles_deep_link():
    js = open('app/static/js/demo.js', encoding='utf-8').read()
    assert 'demoDeepLink' in js and "q.get('test')" in js


def test_new_upload_is_in_sitemap_and_has_a_page_with_its_name(client, db, seo_tests):
    t = Test(title='Brand New Upload – X1', category='engine', level='Operational Level', question_count=2, questions_json='[]')
    db.session.add(t)
    db.session.commit()
    try:
        assert seo.test_path(t) in client.get('/sitemap.xml').get_data(as_text=True)
        r = client.get(seo.test_path(t))
        assert r.status_code == 200 and 'Brand New Upload – X1' in r.get_data(as_text=True)
    finally:
        db.session.delete(t)
        db.session.commit()


def test_test_without_questions_has_no_page(client, db):
    t = Test(title='Empty one', category='deck', level='Operational Level', question_count=0, questions_json='[]')
    db.session.add(t)
    db.session.commit()
    try:
        assert client.get(seo.test_path(t)).status_code == 404
        assert seo.test_path(t) not in client.get('/sitemap.xml').get_data(as_text=True)
    finally:
        db.session.delete(t)
        db.session.commit()


def test_site_address_comes_from_base_url_variable_like_the_emails(client, monkeypatch):
    monkeypatch.setenv('BASE_URL', 'https://maradtest.com')
    assert 'https://maradtest.com/demo' in client.get('/sitemap.xml').get_data(as_text=True)
    assert 'localhost' not in client.get('/sitemap.xml').get_data(as_text=True)
    monkeypatch.delenv('BASE_URL')
    assert 'localhost' not in client.get('/sitemap.xml').get_data(as_text=True)


def test_news_pages_need_login_but_pictures_stay_open(client):
    r = client.get('/feed')
    assert r.status_code == 302 and '/login' in r.headers['Location']
    for url in ('/feed/latest', '/feed/post/1', '/feed/post/1/comments'):
        r = client.get(url)
        assert r.status_code == 401 and r.get_json()['error'] == 'login_required'
    assert client.get('/feed/avatar/1').status_code != 401


def test_signed_in_user_still_reads_the_news(client, free_user):
    with client.session_transaction() as s:
        s['user_id'] = free_user.id
    assert client.get('/feed').status_code == 200
    assert client.get('/feed/latest').status_code == 200


def test_pages_declare_real_icon_files_and_they_load(client):
    html = client.get('/').get_data(as_text=True)
    assert 'img/favicon-48.png' in html and 'img/favicon-192.png' in html and 'href=""' not in html.split('</head>')[0]
    for url in ('/favicon.ico', '/static/img/favicon-48.png', '/static/img/favicon-192.png'):
        r = client.get(url)
        assert r.status_code == 200 and len(r.data) > 100
        assert 'noindex' not in r.headers.get('X-Robots-Tag', '')


def test_every_position_has_a_bulgarian_name_and_titles_differ():
    assert set(seo.POSITION_NAMES_BG) == set(seo.CARD)
    for ton in seo.TONNAGE_LABELS_BG:
        titles = [seo.position_texts('bg', n, c, ton, 3, p)['title'] for c in seo.POSITIONS for p, n, _l in seo.POSITIONS[c]]
        assert len(titles) == len(set(titles))
    assert seo.position_texts('bg', 'x', 'deck', 'up_to_500', 3, 'master')['title'].startswith('Тестове за Капитан до 500 БТ')


def test_contact_popup_emails_copy_instead_of_opening_mail(client):
    for url, copied in (('/', 'Копирано'), ('/en', 'Copied')):
        html = client.get(url).get_data(as_text=True)
        popup = html[html.index('id="contactModal"'):]
        popup = popup[:popup.index('<!--', 20) if '<!--' in popup[20:] else len(popup)]
        assert 'mailto:' not in popup
        assert popup.count('class="ct-row ct-copy"') == 2 and f'data-copied="{copied}"' in popup
        assert 'copyContactEmail' in popup
