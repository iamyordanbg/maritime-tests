"""Администрация, по чиито правила е тестът (не език на превода): единствен източник на допустимите стойности."""

ADMINISTRATIONS = {
    'BG': 'Bulgarian Maritime Administration',
    'US': 'USCG',
}

# Кратко име, което се показва под „Maritime“ в иконката (US Coast Guard издава американските сертификати). Само за администрации, които имат такова.
ADMINISTRATION_ABBREVIATIONS = {'US': 'USCG'}


def abbreviation(code):
    return ADMINISTRATION_ABBREVIATIONS.get(code, '')


# Администрации, чийто въпросник е с категории по режим на плаване (INL / INT / INT/INL): само там се показва етикетът пред въпроса.
CATEGORY_TAG_ADMINISTRATIONS = ('US',)


def shows_category_tags(code):
    return code in CATEGORY_TAG_ADMINISTRATIONS


def is_valid(value):
    return value in ADMINISTRATIONS


def used_codes():
    """Кодовете на администрациите на качените тестове (подредени), за значката на картата „Морски“. NULL (не е зададена) не се показва."""
    from app.extensions import db
    from app.models.test import Test
    rows = db.session.query(Test.administration).filter(Test.administration.isnot(None)).distinct().all()
    return sorted(code for (code,) in rows if code in ADMINISTRATIONS)
