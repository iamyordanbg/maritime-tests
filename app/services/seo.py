"""SEO: public addresses, names of the positions, and the rules for what search engines may index.

Single place for: the site address (config BASE_URL), whether indexing is allowed (production only), the URL of a test page and of a
position page, and which tests get a public page (the ones the free demo lists: a tonnage is set and there are questions).
The order of the positions and the level of each one mirror the free demo (static/js/demo.js: RANKS, ENGINE_RANKS, rankLevelMap);
tests/integration/test_seo.py compares the two, so they cannot drift apart silently.
"""
import os
import re

from app.models.test import Test
from app.services.demo import category_key, level_key
from app.services.email import base_url
from app.services.tonnage import TONNAGES

# (id, name, level_key) in the order the demo shows them. Ratings are one card per department.
POSITIONS = {
    'deck': (
        ('master', 'Captain / Master Mariner', 'management'),
        ('chief', 'Chief Officer', 'management'),
        ('second', 'Second Officer', 'operational'),
        ('third', 'Third Officer', 'operational'),
        ('cadet', 'Deck Cadet', 'operational'),
        ('ratings', 'Deck Ratings', 'support'),
    ),
    'engine': (
        ('chiefeng', 'Chief Engineer', 'management'),
        ('secondeng', 'Second Engineer', 'management'),
        ('electrical', 'ETO', 'eto'),
        ('thirdeng', 'Third Engineer', 'operational'),
        ('fourtheng', 'Fourth Engineer', 'operational'),
        ('enginecadet', 'Engine Cadet', 'operational'),
        ('ratings', 'Engine Ratings', 'support'),
    ),
}
DEPARTMENT_NAMES = {'deck': 'Deck', 'engine': 'Engine'}
LEVEL_NAMES = {'management': 'Management Level', 'operational': 'Operational Level', 'eto': 'Electro-Technical Officer',
               'support': 'Ratings'}

# Pages search engines may index. Everything else (account, admin, tests being taken, API) answers with "noindex".
INDEXABLE_PATHS = ('/', '/en', '/demo', '/about', '/terms', '/privacy', '/cookies')
INDEXABLE_PREFIXES = ('/tests/', '/positions/')

_CYRILLIC = dict(zip('абвгдежзийклмнопрстуфхцчшщъьюя',
                     ['a', 'b', 'v', 'g', 'd', 'e', 'zh', 'z', 'i', 'y', 'k', 'l', 'm', 'n', 'o', 'p', 'r', 's', 't', 'u', 'f', 'h', 'ts',
                      'ch', 'sh', 'sht', 'a', 'y', 'yu', 'ya']))


def indexing_allowed():
    """Only the production environment may be indexed; previews (PR environments), local runs and tests answer "noindex"."""
    return os.environ.get('RAILWAY_ENVIRONMENT_NAME', '') == 'production'


def site_url():
    """Public address of the site: the same single source as the links in the emails (variable BASE_URL, services/email.py)."""
    return base_url().rstrip('/')


def absolute(path):
    return site_url() + path


def is_indexable_path(path):
    return path in INDEXABLE_PATHS or path.startswith(INDEXABLE_PREFIXES)


def slugify(text):
    """Latin letters and digits separated by dashes (Bulgarian titles are transliterated)."""
    out = ''.join(_CYRILLIC.get(ch, ch) for ch in (text or '').lower())
    return re.sub(r'[^a-z0-9]+', '-', out).strip('-')[:80]


def category_of(test):
    return category_key(test.category)


def level_key_of(test):
    return level_key(test.level)


def positions_for(test):
    """The position cards of the free demo that hold this test, in demo order: [(id, name), ...]."""
    key = level_key_of(test)
    return [(pid, name) for pid, name, lvl in POSITIONS[category_of(test)] if lvl == key]


def indexable_tests():
    """Tests with a public page: every uploaded test that has questions, under the name it was uploaded with (a tonnage is optional)."""
    return (Test.query.filter(Test.question_count > 0)
            .order_by(Test.category, Test.level, Test.id).all())


def test_path(test):
    return f'/tests/{test.id}-{slugify(test.title)}'.rstrip('-')


def position_path(category, position_id, tonnage):
    return f'/positions/{category}-{position_id}-{tonnage.replace("_", "-")}'


def parse_position(slug):
    """'deck-master-over-500' -> ('deck', 'master', 'over_500'), or None when it is not a valid position page."""
    m = re.fullmatch(r'(deck|engine)-([a-z]+)-(over-500|up-to-500)', slug or '')
    if not m:
        return None
    category, pid, tonnage = m.group(1), m.group(2), m.group(3).replace('-', '_')
    if pid not in {p[0] for p in POSITIONS[category]} or tonnage not in TONNAGES:
        return None
    return category, pid, tonnage


def position_tests(category, position_id, tonnage):
    """Tests shown on a position card of the demo (department + level + tonnage)."""
    level = next(lvl for pid, _n, lvl in POSITIONS[category] if pid == position_id)
    return [t for t in indexable_tests() if t.tonnage == tonnage and category_of(t) == category and level_key_of(t) == level]


def position_name(category, position_id):
    return next(n for pid, n, _l in POSITIONS[category] if pid == position_id)


def demo_link(test=None, category=None, position_id=None, tonnage=None):
    """Address of the free demo that opens the card of the position (and highlights the test)."""
    if test is not None:
        return f'/demo?test={test.id}'
    return f'/demo?category={category}&position={position_id}&tonnage={tonnage}'


# Private areas: asked not to be crawled (robots.txt) and answered with "noindex" even if somebody links to them.
PRIVATE_PREFIXES = ('/admin', '/dashboard', '/library', '/history', '/all-mistakes', '/result', '/settings', '/simulator', '/test/',
                    '/demo/test/', '/login', '/register', '/logout', '/activate', '/billing', '/support', '/notifications', '/news')


def site_description(lang='bg'):
    if lang == 'en':
        return ('Practice tests and exam simulators for maritime certification: deck and engine officers and ratings, with questions from the '
                'Bulgarian Maritime Administration. Try the free demo.')
    return ('Тестове за степен и тестови въпроси за правоспособност на море: тестове Морска администрация за палуба и машина, симулатор на изпита '
            'и анализ на грешките.')


def test_description(test, positions, tonnage_label):
    for_whom = ' for ' + ', '.join(n for _p, n in positions) if positions else ''
    vessel = f' ({tonnage_label})' if tonnage_label else ''
    return (f'{test.title}: {test.question_count} questions{for_whom}{vessel}. '
            f'Practice online in the free demo, questions from the Bulgarian Maritime Administration.')


def position_description(name, department, tonnage_label, count):
    return (f'{name} exam tests, {department} department, {tonnage_label}: {count} test{"" if count == 1 else "s"} with questions from the '
            f'Bulgarian Maritime Administration. Try them in the free demo.')


def _provider():
    return {'@type': 'Organization', 'name': 'MARADTEST.COM', 'url': site_url()}


def site_jsonld(lang='bg'):
    """Organization + website of the landing page (schema.org)."""
    return {'@context': 'https://schema.org', '@graph': [
        {'@type': 'Organization', 'name': 'MARADTEST.COM', 'url': site_url(), 'logo': absolute('/static/img/favicon-192.png')},
        {'@type': 'WebSite', 'name': 'MARADTEST.COM', 'url': site_url(), 'description': site_description(lang), 'inLanguage': lang},
    ]}


def test_jsonld(test, positions, tonnage_label, path):
    data = {'@context': 'https://schema.org', '@type': 'LearningResource', 'name': test.title, 'url': absolute(path),
            'learningResourceType': 'Practice test', 'provider': _provider(),
            'description': test_description(test, positions, tonnage_label), 'educationalLevel': LEVEL_NAMES.get(level_key_of(test), '')}
    if positions:
        data['about'] = [n for _p, n in positions]
    return data
