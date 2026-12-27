"""Администрация, по чиито правила е тестът (не език на превода): единствен източник на допустимите стойности."""

ADMINISTRATIONS = {
    'BG': 'Bulgarian Maritime Administration',
    'US': 'USCG',
}

# Администрации, чийто въпросник е с категории по режим на плаване (INL / INT / INT/INL): само там се показва етикетът пред въпроса.
CATEGORY_TAG_ADMINISTRATIONS = ('US',)


def shows_category_tags(code):
    return code in CATEGORY_TAG_ADMINISTRATIONS


# Администрации, при които тонажът не е част от въпросника (САЩ: Rules of the Road е един и същ за всички степени) - там тестът няма тонаж
# (NULL = „не се прилага“), в библиотеката и демото няма стъпка „500 GT / до 500 GT“, а при качване полето Tonnage се скрива.
NO_TONNAGE_ADMINISTRATIONS = ('US',)


def has_tonnage(code):
    return code not in NO_TONNAGE_ADMINISTRATIONS


# Administrations whose Deck department is split by navigation area (USCG: Oceans or Near Coastal, Great Lakes and Inland, River, Additional,
# Towing Vessel, MODU): an extra step between the Deck card and the positions, in the library and the demo.
AREA_ADMINISTRATIONS = ('US',)


def has_areas(code):
    return code in AREA_ADMINISTRATIONS


def is_valid(value):
    return value in ADMINISTRATIONS


def used_codes():
    """Кодовете на администрациите на качените тестове (подредени), за значката на картата „Морски“. NULL (не е зададена) не се показва."""
    from app.extensions import db
    from app.models.test import Test
    rows = db.session.query(Test.administration).filter(Test.administration.isnot(None)).distinct().all()
    return sorted(code for (code,) in rows if code in ADMINISTRATIONS)
