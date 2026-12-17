"""Interface language of the signed-in app (and the shared picker).

One set of templates, one dictionary (services/i18n_bg.py): a template writes {{ _('English text') }} and gets the
Bulgarian text when the visitor chose Bulgarian. The choice is the cookie "landing_lang" (the same one the landing
picker sets), so the whole site follows one language. The admin panel is English only.
A text that has no Bulgarian entry is shown in English (tests/unit/test_i18n.py makes sure every template text has one).
"""
from flask import request, has_request_context

from app.services.geo_lang import lang_for_request
from app.services.i18n_bg import BG

SUPPORTED = ('bg', 'en')
DEFAULT_LANG = 'en'        # admin panel / no request
# First visit with no choice yet: by the IP country (services/geo_lang.py: Bulgaria -> Bulgarian, elsewhere -> English; search
# engines always get the standard version). When the IP cannot be placed: Bulgarian, as all tests are by the Bulgarian Maritime
# Administration. The visitor's own choice (cookie) always wins.
FIRST_VISIT_LANG = 'bg'
COOKIE_NAME = 'landing_lang'
COOKIE_MAX_AGE = 31536000   # 1 year
LANDING_LANG = {'auth.index': 'bg', 'auth.index_en': 'en'}


def current_lang():
    if not has_request_context():
        return DEFAULT_LANG
    cached = request.environ.get('maradtest.ui_lang')
    if cached:
        return cached
    bp = request.blueprint or ''
    if bp.startswith('admin'):
        lang = DEFAULT_LANG
    elif request.endpoint in LANDING_LANG:
        lang = LANDING_LANG[request.endpoint]   # the landing page decides, so its popups match the page language
    else:
        lang = request.cookies.get(COOKIE_NAME)
        if lang not in SUPPORTED:
            lang = lang_for_request() or FIRST_VISIT_LANG   # first visit: by the visitor's IP country, else the default
    request.environ['maradtest.ui_lang'] = lang
    return lang


def js_texts():
    """The dictionary the page gives to JavaScript as window.I18N (empty for English)."""
    from app.services.i18n_bg_js import BG_JS
    return BG_JS if current_lang() == 'bg' else {}


def translate(text, lang=None):
    """The text in the interface language (English texts are the keys)."""
    lang = lang or current_lang()
    if lang == 'bg':
        return BG.get(text, text)
    return text
