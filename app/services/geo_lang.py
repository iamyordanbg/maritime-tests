"""Език на първо посещение по IP на посетителя: от България - български, от другаде - английски.

Страната се чете офлайн от пакета geoip2fast (без заявки навън). Ако IP-то не може да се определи (локален адрес,
IPv6 извън базата), решението не се измисля тук - викащият ползва обичайния си език (services/i18n.py FIRST_VISIT_LANG).
Изборът на посетителя (бисквитката landing_lang) винаги е с предимство - това се проверява от викащия.
"""
import re
from functools import lru_cache

from flask import request

HOME_COUNTRY = 'BG'
_BOT_RE = re.compile(r'bot|crawl|spider|slurp|facebookexternalhit|preview', re.I)   # търсачките виждат винаги стандартната версия (SEO)


@lru_cache(maxsize=1)
def _db():
    from geoip2fast import GeoIP2Fast
    return GeoIP2Fast(verbose=False)


def client_ip():
    return request.headers.get('X-Forwarded-For', request.remote_addr or '').split(',')[0].strip()


@lru_cache(maxsize=4096)
def country_of(ip):
    """Двубуквен код на държавата или None, ако не може да се определи."""
    if not ip:
        return None
    try:
        res = _db().lookup(ip)
    except Exception:
        return None
    code = getattr(res, 'country_code', None)
    return code if code and code != '--' else None


def lang_for_request():
    """'bg' (IP от България), 'en' (IP от друга държава) или None (неизвестно / търсачка)."""
    if _BOT_RE.search(request.headers.get('User-Agent', '')):
        return None
    code = country_of(client_ip())
    if code is None:
        return None
    return 'bg' if code == HOME_COUNTRY else 'en'
