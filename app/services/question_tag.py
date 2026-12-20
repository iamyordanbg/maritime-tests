"""Етикет на режима пред въпроса (INL / INT / INT/INL или раздел: ATON, METEO ...) за администрациите, които го ползват (services/administration.py).

Откъде идва: при качване на тест за такава администрация импортерът взема колоната „Category“ на файла (BOTH INTERNATIONAL & INLAND /
INLAND ONLY / INTERNATIONAL ONLY, абревиатура на раздел или „[АБРЕВИАТУРА]“ на първия ред и пълното име под нея) и я записва като поле `tag`
на въпроса (`apply_category_tags`). Етикет в началото на текста
("[INL] Which light(s) ...") също се разпознава и се отделя в `tag` при показване (`with_tags`). Интерфейсът рисува `tag` като малка
значка (css/reading-theme.css .q-tag), а текстът на въпроса остава чист.
"""
import re

# Единствен източник на етикетите и на името, което се показва при посочване с мишката. Режим на плаване (Rules of the Road) и раздел на
# Navigation General и тема на Navigation Problems (SPEED ... BRG). Нов етикет = нов ред тук (импортерът, показването и подсказката го вземат оттук).
TAG_TITLES = {
    'INT/INL': 'International and Inland',
    'INL': 'Inland',
    'INT': 'International',
    'ATON': 'Aids to Navigation',
    'METEO': 'Meteorology',
    'INSTR': 'Instruments',
    'ASTRO': 'Astronomy',
    'CHARTS': 'Charts',
    'PROC': 'Procedures',
    'TIDES': 'Tides and Currents',
    'RULES': 'Rules',
    'SPEED': 'Speed by RPM',
    'TICK': 'Time Tick',
    'FUEL': 'Fuel Consumption',
    'CELEST': 'Celestial Observations',
    'COMP': 'Compass Course',
    'TRACK': 'Ocean Track Plotting',
    'BRG': 'Bearing and Distance Off',
}
# Дългите имена на раздел (както идват от HTML източниците) също се разпознават в колоната „Category“.
_SECTION_NAMES = {'AIDS': 'ATON', 'AIDS TO NAVIGATION': 'ATON', 'METEOROLOGY': 'METEO', 'INSTRUMENTS': 'INSTR', 'ASTRONOMY': 'ASTRO',
                  'PROCEDURES': 'PROC', 'TIDES AND CURRENTS': 'TIDES', 'SPEED BY RPM': 'SPEED', 'TIME TICK': 'TICK',
                  'FUEL CONSUMPTION': 'FUEL', 'CELESTIAL OBSERVATIONS': 'CELEST', 'COMPASS COURSE': 'COMP',
                  'OCEAN TRACK PLOTTING': 'TRACK', 'BEARING AND DISTANCE OFF': 'BRG'}
_SECTION_TAGS = ('ATON', 'METEO', 'INSTR', 'ASTRO', 'CHARTS', 'PROC', 'TIDES', 'RULES', 'SPEED', 'TICK', 'FUEL', 'CELEST', 'COMP', 'TRACK', 'BRG')
_BRACKET_RE = re.compile(r'^\s*\[([^\]]+)\]')

TAG_RE = re.compile(r'^\s*\[(' + '|'.join(sorted((re.escape(t) for t in TAG_TITLES), key=len, reverse=True)) + r')\]\s*')


def tag_title(tag):
    """Пълното име на етикета (за подсказката при посочване) или None."""
    return TAG_TITLES.get(tag)


def split_tag(text):
    """(етикет или None, текстът без етикета)."""
    m = TAG_RE.match(text or '')
    if not m:
        return None, text
    return m.group(1), text[m.end():]


def tag_from_category(text):
    """Етикет по текста на категорията от файла: INT/INL, INL, INT, абревиатура на раздел или тема (ATON, METEO, CELEST ...), в т.ч. във вид
    „[CELEST]“ и пълното име на втория ред; None, ако е празна или непозната."""
    bracket = _BRACKET_RE.match(text or '')
    if bracket and bracket.group(1).strip().upper() in TAG_TITLES:
        return bracket.group(1).strip().upper()
    words = (text or '').upper().strip()
    if words in _SECTION_TAGS:
        return words
    if words in _SECTION_NAMES:
        return _SECTION_NAMES[words]
    inland, international = 'INLAND' in words, 'INTERNATIONAL' in words
    if inland and international:
        return 'INT/INL'
    if inland:
        return 'INL'
    if international:
        return 'INT'
    return None


def apply_category_tags(questions, administration):
    """Въпросите за записване: колоната „Category“ на файла става `tag` (само за администрация с етикети), иначе се изхвърля."""
    from app.services.administration import shows_category_tags
    keep = shows_category_tags(administration)
    out = []
    for q in questions:
        q = dict(q)
        tag = tag_from_category(q.pop('category', None)) if keep else None
        q.pop('category', None)
        if tag:
            q['tag'] = tag
        out.append(q)
    return out


def with_tags(questions):
    """Копие на въпросите, в което водещият етикет е преместен от `question` в `tag`. Въпрос без етикет остава без `tag`."""
    out = []
    for q in questions:
        tag, rest = (q.get('tag'), q.get('question')) if q.get('tag') else split_tag(q.get('question'))
        out.append({**q, 'question': rest, 'tag': tag, 'tag_title': tag_title(tag)} if tag else q)
    return out
