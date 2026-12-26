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


def test_simulator_menu_has_no_language_picker():
    assert '_app_lang.html' not in SIM and '.sim-menu .app-lang' not in SIM_CSS     # the language is chosen only in the account settings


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


def test_deck_engine_cards_are_scrolled_into_view_after_the_tonnage_choice():
    """Short phones: after 500 GT / Up to 500 GT the Deck / Engine cards must not stay half hidden under the bottom edge / the bottom menu."""
    assert 'function libRevealEnd(' in TON_JS and 'function libIsPhone(' in TON_JS and "(max-width: 767px)" in TON_JS
    select = TON_JS.split('function selectTonnage(')[1].split('\n}\n')[0]
    assert "libRevealEnd('deptSelect')" in select
    back = TON_JS.split('function libBackFromDept(')[1].split('\n}\n')[0]
    assert "libRevealEnd('deptSelect')" in back                                      # also when coming back from a department
    assert 'libRevealOff' in TON_JS.split('function libRevealEnd(')[1].split('\n}\n')[0]   # a search that jumps to a test keeps its own scroll
    assert 'scroll-margin-bottom: calc(68px + env(safe-area-inset-bottom, 0px) + 16px)' in TON_CSS


def test_deck_engine_reveal_scroll_is_one_continuous_ease_not_steps():
    """The scroll follows the opening cards frame by frame (requestAnimationFrame easing), no setTimeout wait + second smooth scroll, no instant snap to the top on phones."""
    end = TON_JS.split('function libRevealEnd(')[1].split('\n}\n')[0]
    assert 'requestAnimationFrame' in end and 'setTimeout' not in end and 'prefers-reduced-motion' in end
    select = TON_JS.split('function selectTonnage(')[1].split('\n}\n')[0]
    assert 'if (libRevealOff || !libIsPhone()) libScrollTop();' in select
