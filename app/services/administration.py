"""Администрация, по чиито правила е тестът (не език на превода): единствен източник на допустимите стойности."""

ADMINISTRATIONS = {
    'BG': 'Bulgarian Maritime Administration',
}


def is_valid(value):
    return value in ADMINISTRATIONS


def used_codes():
    """Кодовете на администрациите на качените тестове (подредени), за значката на картата „Морски“. NULL (не е зададена) не се показва."""
    from app.extensions import db
    from app.models.test import Test
    rows = db.session.query(Test.administration).filter(Test.administration.isnot(None)).distinct().all()
    return sorted(code for (code,) in rows if code in ADMINISTRATIONS)
