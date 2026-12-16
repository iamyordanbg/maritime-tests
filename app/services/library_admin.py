"""Коя администрация (държава, флаг) е избрана в библиотеката и демото.

Флагът е държавата на тестовете (BG, US ... = services/administration.py; кодът е и ISO кодът на държавата). Показват се само
администрациите, за които има качени тестове. Кой флаг е избран:
  1) бисквитката lib_admin (изборът на посетителя, слага се от static/js/library-flags.js) - ако още има тестове;
  2) иначе държавата по IP (services/geo_lang.py) - ако за нея има тестове;
  3) иначе първата администрация с тестове.
Езикът е отделен избор (services/i18n.py) и не зависи от флага.
"""
from flask import request, has_request_context

from app.services.administration import ADMINISTRATIONS, used_codes

COOKIE_NAME = 'lib_admin'
COOKIE_MAX_AGE = 31536000   # 1 year


def available():
    """Кодовете на администрациите с качени тестове, в реда на services/administration.py."""
    used = set(used_codes())
    return [code for code in ADMINISTRATIONS if code in used]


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
