"""Language picker in the BG simulator menu (last item) and in the settings (last row); the phone demo effect of PR 20 (reveal + title fold) without the flags / US parts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIM = (ROOT / 'app/templates/user/simulator.html').read_text()
SIDEBAR = (ROOT / 'app/templates/layouts/user_sidebar.html').read_text()
LANG_CSS = (ROOT / 'app/static/css/lang-switch.css').read_text()
SIM_CSS = (ROOT / 'app/static/css/simulator-bg.css').read_text()
TON_JS = (ROOT / 'app/static/js/library-tonnage.js').read_text()
TON_CSS = (ROOT / 'app/static/css/library-tonnage.css').read_text()
DEMO_CSS = (ROOT / 'app/static/css/demo.css').read_text()
DEMO_JS = (ROOT / 'app/static/js/demo.js').read_text()
LIB_JS = (ROOT / 'app/static/js/library.js').read_text()


def test_simulator_menu_ends_with_the_shared_language_picker():
    menu = SIM.split('id="simMenu"')[1].split('{% endif %}')[0]
    assert "{% set lang_variant = 'inline' %}{% include '_app_lang.html' %}" in menu
    assert menu.rindex("_app_lang.html") > menu.index("{{ _('Exit') }}")          # after Settings and Exit = at the bottom
    assert '.sim-menu .app-lang' in SIM_CSS


def test_settings_have_the_language_as_the_last_row_of_general():
    general = SIDEBAR.split('id="stab-content-general"')[1].split('<!-- ACCOUNT -->')[0]
    assert "{% set lang_variant = 'row' %}{% include '_app_lang.html' %}" in general
    assert general.rindex('sm-lang-row') > general.index('tips-toggle')           # under the last existing row
    assert '.lang-pick--row' in LANG_CSS


def test_demo_phone_effect_is_ported_without_flags_or_areas():
    assert 'function libReveal(' in TON_JS and "(max-width: 767px)" in TON_JS and "libReveal('tonnageStep')" in TON_JS
    assert 'function libFlagsMode(' in TON_JS and 'function libEnterDept(' in TON_JS
    assert 'libEnterDept();' in DEMO_JS and 'libEnterDept();' in LIB_JS
    assert '.demo-hero.is-gone' in DEMO_CSS and 'scroll-margin-top: 78px' in TON_CSS
    for us_only in ('areaStep', 'libPickArea', 'libHasAreas', 'libNoTonnage', 'lib-flags'):
        assert us_only not in TON_JS and us_only not in TON_CSS                     # nothing of the US / flags interface
