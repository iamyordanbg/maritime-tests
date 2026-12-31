"""Език на първо посещение: от България - български, от другаде - английски.

1. По IP на посетителя. Страната се чете офлайн от пакета geoip2fast (IPv4 и IPv6, без заявки навън).
2. Railway понякога подава вместо него адреса на свой междинен сървър (Fastly). Такъв адрес не се брои. Ако истинският липсва, или
   страната не е България, браузърът казва часовата си зона (js/first-lang.js -> бисквитката first_lang) и тя решава.
Изборът на посетителя (бисквитката landing_lang) винаги е с предимство - това се проверява от викащия. Търсачките виждат стандартната версия.
"""
import ipaddress
import os
import re
from functools import lru_cache

from flask import request

HOME_COUNTRY = 'BG'
_BOT_RE = re.compile(r'bot|crawl|spider|slurp|facebookexternalhit|preview', re.I)   # търсачките виждат винаги стандартната версия (SEO)

FIRST_LANG_COOKIE = 'first_lang'          # what js/first-lang.js found; until the browser is closed
# The servers of Fastly, which stand before Railway (https://api.fastly.com/public-ip-list): never a visitor
_CDN = [ipaddress.ip_network(n) for n in (
    '23.235.32.0/20', '43.249.72.0/22', '103.244.50.0/24', '103.245.222.0/23', '103.245.224.0/24', '104.156.80.0/20', '140.248.64.0/18',
    '140.248.128.0/17', '146.75.0.0/17', '151.101.0.0/16', '157.52.64.0/18', '167.82.0.0/17', '167.82.128.0/20', '167.82.160.0/20',
    '167.82.224.0/20', '172.111.64.0/18', '185.31.16.0/22', '199.27.72.0/21', '199.232.0.0/16', '2a04:4e40::/32', '2a04:4e42::/32')]


@lru_cache(maxsize=1)
def _db():
    import geoip2fast
    path = os.path.join(os.path.dirname(geoip2fast.__file__), 'geoip2fast-ipv6.dat.gz')          # has IPv4 and IPv6
    return geoip2fast.GeoIP2Fast(verbose=False, geoip2fast_data_file=path)


def visitor_ip():
    """The address of the visitor ('' = the hosting did not give it). Only for the language: a header can be written by anybody."""
    given = [request.headers.get('Fastly-Client-IP', ''), *request.headers.get('X-Forwarded-For', '').split(','), request.headers.get('X-Real-IP', '')]
    for ip in (g.strip() for g in given):
        try:
            address = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if address.is_global and not any(address in net for net in _CDN if net.version == address.version):
            return ip
    return ''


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


def _is_bot():
    return bool(_BOT_RE.search(request.headers.get('User-Agent', '')))


def lang_for_request():
    """'bg' (from Bulgaria), 'en' (from another country) or None (unknown / a search engine)."""
    if _is_bot():
        return None
    told = request.cookies.get(FIRST_LANG_COOKIE)
    if told in ('bg', 'en'):
        return told
    code = country_of(visitor_ip())
    if code is None:
        return None
    return 'bg' if code == HOME_COUNTRY else 'en'


def ask_browser():
    """The page has to load js/first-lang.js: a first visit that the address alone does not place in Bulgaria."""
    return (request.method == 'GET' and not _is_bot() and request.cookies.get('landing_lang') not in ('bg', 'en')
            and request.cookies.get(FIRST_LANG_COOKIE) not in ('bg', 'en') and lang_for_request() != 'bg')
