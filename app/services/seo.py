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
# Bulgarian names of the positions on the public pages (approved by the owner). The demo itself keeps the English names.
POSITION_NAMES_BG = {
    ('deck', 'master'): 'Капитан', ('deck', 'chief'): 'Старши помощник',
    ('deck', 'second'): 'Вахтен помощник (втори помощник)', ('deck', 'third'): 'Вахтен помощник (трети помощник)',
    ('deck', 'cadet'): 'Кадет (палуба)', ('deck', 'ratings'): 'Изпълнителен състав (палуба)',
    ('engine', 'chiefeng'): 'Главен механик', ('engine', 'secondeng'): 'Втори механик', ('engine', 'electrical'): 'Електромеханик',
    ('engine', 'thirdeng'): 'Вахтен механик (трети механик)', ('engine', 'fourtheng'): 'Вахтен механик (четвърти механик)',
    ('engine', 'enginecadet'): 'Кадет (машина)', ('engine', 'ratings'): 'Изпълнителен състав (машина)',
}

# What the position card of the free demo shows next to the epaulette: (stripes, second line). Mirrors static/js/demo.js (RANKS, ENGINE_RANKS,
# renderRatings); tests/integration/test_seo.py compares them.
CARD = {
    ('deck', 'master'): (4, 'Captain · Management Level'),
    ('deck', 'chief'): (3, 'Chief Officer · Management Level'),
    ('deck', 'second'): (2, 'Second Officer · Operational Level'),
    ('deck', 'third'): (1, 'Third Officer · Operational Level'),
    ('deck', 'cadet'): (0, 'Deck Cadet · Academy Level'),
    ('deck', 'ratings'): (0, 'Bosun · Able Seaman · Ordinary Seaman'),
    ('engine', 'chiefeng'): (4, 'Chief Engineer · Management Level'),
    ('engine', 'secondeng'): (3, 'Second Engineer · Management Level'),
    ('engine', 'electrical'): (3, 'Electrical Officer'),
    ('engine', 'thirdeng'): (2, 'Third Engineer · Operational Level'),
    ('engine', 'fourtheng'): (1, 'Fourth Engineer · Operational Level'),
    ('engine', 'enginecadet'): (0, 'Engine Cadet · Academy Level'),
    ('engine', 'ratings'): (0, 'Motorman · Oiler · Wiper'),
}
DEPARTMENT_NAMES = {'deck': 'Deck', 'engine': 'Engine'}
DEPARTMENT_NAMES_BG = {'deck': 'палубна команда', 'engine': 'машинна команда'}
TONNAGE_LABELS_BG = {'over_500': 'над 500 БТ', 'up_to_500': 'до 500 БТ'}     # БТ = брутен тонаж (GT)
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
        return 'Practice tests for Bulgarian Maritime Administration exams: deck and engine, exam simulator and mistake analysis. Try the free demo.'
    return ('Тестове за степен и тестови въпроси за правоспособност на море: тестове Морска администрация за палуба и машина, симулатор на изпита '
            'и анализ на грешките.')


def test_description(test, positions, tonnage_label):
    for_whom = ' for ' + ', '.join(n for _p, n in positions) if positions else ''
    vessel = f' ({tonnage_label})' if tonnage_label else ''
    return (f'{test.title}: {test.question_count} questions{for_whom}{vessel}. '
            f'Practice online in the free demo, questions from the Bulgarian Maritime Administration.')


def position_description(name, department, tonnage_label, count):
    return (f'{name} exam tests ({department}, {tonnage_label}): {count} test{"" if count == 1 else "s"} with Bulgarian Maritime '
            f'Administration questions. Try them free.')


def _plural_bg(n, one, many):
    return f'{n} {one if n == 1 else many}'


def position_texts(lang, name, category, tonnage, count, position_id=None):
    """All the words of a position page in the page language: title (<=60), description (<=155), H1, intro, labels.
    Position names stay as the free demo shows them (English); the rest is in the visitor's language."""
    if lang == 'bg':
        name = POSITION_NAMES_BG.get((category, position_id), name)
        dept, ton = DEPARTMENT_NAMES_BG[category], TONNAGE_LABELS_BG[tonnage]
        tests = _plural_bg(count, 'тест', 'теста')
        title = next((c for c in (f'Тестове за {name} {ton} | Морска администрация', f'Тестове за {name} {ton} | MARADTEST.COM',
                                  f'Тестове за {name} {ton}') if len(c) <= 60), f'Тестове за {name}'[:60])
        return {
            'title': title,
            'description': (f'Тестове Морска администрация за {name} ({dept}, {ton}): {tests} с въпроси за изпит. '
                            f'Решавай безплатно в демото.'),
            'h1': f'Тестове за {name} {ton}', 'name': name,
            'lead': f'{dept.capitalize()} · {ton} · {tests}',
            'intro': (f'Тестови въпроси за изпит пред Морска администрация за позиция {name}, {dept}, {ton}. '
                      f'Избери тест и го зареди в безплатното демо.'),
            'home': 'Начало', 'demo': 'Демо', 'available': 'Налични тестове', 'load': 'Load',
            'questions': lambda n: _plural_bg(n, 'въпрос', 'въпроса'), 'open': f'Отвори {name} в безплатното демо',
        }
    department, tonnage_label = DEPARTMENT_NAMES[category], TONNAGES[tonnage]
    return {
        'title': next((c for c in (f'{name} exam tests, {tonnage_label} | MARADTEST.COM', f'{name} exam tests, {tonnage_label}')
                       if len(c) <= 60), f'{name} exam tests'[:60]),
        'description': position_description(name, department, tonnage_label, count),
        'h1': f'{name} exam tests',
        'lead': f'{department} · {tonnage_label} · {count} test{"" if count == 1 else "s"}',
        'intro': (f'Bulgarian Maritime Administration exam questions for {name}, {department} department, {tonnage_label}. '
                  f'Pick a test and load it in the free demo.'),
        'name': name, 'home': 'Home', 'demo': 'Free demo', 'available': 'Available tests', 'load': 'Load',
        'questions': lambda n: f'{n} question{"" if n == 1 else "s"}', 'open': f'Open {name} in the free demo',
    }


def position_links():
    """Every position page that exists (has tests), for the links in the footer of the landing page: [{'path', 'bg', 'en'}, ...]."""
    seen, out = set(), []
    for t in indexable_tests():
        if t.tonnage not in TONNAGES:
            continue
        for pid, name in positions_for(t):
            key = (category_of(t), pid, t.tonnage)
            if key not in seen:
                seen.add(key)
                out.append((key, name))
    order = {(c, p[0]): i for c in POSITIONS for i, p in enumerate(POSITIONS[c])}
    out.sort(key=lambda kn: (kn[0][2] != 'over_500', kn[0][0] != 'deck', order[(kn[0][0], kn[0][1])]))
    return [{'path': position_path(*key), 'bg': f'{POSITION_NAMES_BG[key[:2]]} · {TONNAGE_LABELS_BG[key[2]]}', 'en': f'{name} · {TONNAGES[key[2]]}'}
            for key, name in out]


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
