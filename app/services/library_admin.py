"""Коя администрация (държава, флаг) е избрана в библиотеката и демото.

Флагът е държавата на тестовете (BG, US ... = services/administration.py; кодът е и ISO кодът на държавата). Показват се само
администрациите, за които има качени тестове. Кой флаг е избран:
  1) бисквитката lib_admin (изборът на посетителя, слага се от static/js/library-flags.js) - ако още има тестове;
  2) иначе държавата по IP (services/geo_lang.py) - ако за нея има тестове;
  3) иначе първата администрация с тестове.
Логнат потребител, който вече е избрал тест(ове): библиотеката му е само на държавата (държавите) на избраните тестове -
без избор на флаг (lock_to_user_tests). Каросел има само докато още няма избор (нов потребител, демо).
Езикът е отделен избор (services/i18n.py) и не зависи от флага.
"""
from flask import request, has_request_context

from app.services.administration import ADMINISTRATIONS, used_codes

COOKIE_NAME = 'lib_admin'
COOKIE_MAX_AGE = 31536000   # 1 year


LOCK_KEY = 'maradtest.lib_locked'


def available():
    """Кодовете на администрациите с качени тестове, в реда на services/administration.py. Ако потребителят вече е избрал
    тест(ове) (lock_to_user_tests) - само администрациите на избраните тестове."""
    used = set(used_codes())
    codes = [code for code in ADMINISTRATIONS if code in used]
    locked = request.environ.get(LOCK_KEY) if has_request_context() else None
    return [c for c in codes if c in locked] if locked else codes


def lock_to_user_tests(user, selected_test_ids):
    """Ограничава библиотеката до държавата (държавите) на вече избраните тестове на потребителя. Без избрани тестове или
    когато за тях няма зададена администрация - нищо не се ограничава. Вика се преди current()/only_current()."""
    if not has_request_context():
        return
    from app.models.test import Test
    ids = [i for i in selected_test_ids if i]
    codes = set()
    if ids:
        rows = Test.query.with_entities(Test.administration).filter(Test.id.in_(ids)).distinct().all()
        codes = {c for (c,) in rows if c in ADMINISTRATIONS}
    request.environ[LOCK_KEY] = sorted(codes)
    request.environ.pop('maradtest.lib_admin', None)      # current() се смята наново с ограничението


def current():
    """Избраната администрация или None, ако още няма качени тестове."""
    if not has_request_context():
        return None
    cached = request.environ.get('maradtest.lib_admin')
    if cached is not None:
        return cached or None
    codes = available()
    chosen = None
    if codes:
        from app.services.geo_lang import client_ip, country_of
        cookie = request.cookies.get(COOKIE_NAME)
        country = country_of(client_ip())
        chosen = cookie if cookie in codes else (country if country in codes else codes[0])
    request.environ['maradtest.lib_admin'] = chosen or ''
    return chosen


def only_current(query):
    """Заявка към Test, ограничена до избраната администрация. Тест без зададена администрация (NULL) не се скрива тихо - показва се
    под всеки флаг. Без промяна, ако още няма качени тестове."""
    from sqlalchemy import or_
    from app.models.test import Test
    code = current()
    return query.filter(or_(Test.administration == code, Test.administration.is_(None))) if code else query
