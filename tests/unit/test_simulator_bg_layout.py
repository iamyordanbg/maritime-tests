"""BG simulator: slim one-screen layout on PHONES only (header counter/timer/menu, Back-Finish-Continue row); everything else stays classic."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / 'app/templates/user/simulator.html').read_text()
JS = (ROOT / 'app/static/js/simulator.js').read_text()
MENU_JS = (ROOT / 'app/static/js/simulator-menu.js').read_text()
CSS = (ROOT / 'app/static/css/simulator-bg.css').read_text()
THEME = (ROOT / 'app/static/css/reading-theme.css').read_text()
PREFS = (ROOT / 'app/static/js/reading-prefs.js').read_text()


def _outside_phone_block(css):
    """CSS text outside the @media (max-width: 767px) { ... } block."""
    start = css.index('@media (max-width: 767px)')
    return css[:start]


def test_bg_layout_only_on_phones_for_bg_tests():
    assert 'data-admin="{{ test.administration or \'\' }}"' in HTML
    assert "{% if test.administration == 'BG' %}" in HTML                       # the menu is rendered for BG tests only
    assert "dataset.admin === 'BG'" in JS and "matchMedia('(max-width: 767px)')" in JS
    outside = _outside_phone_block(CSS)
    assert '#simContent' not in outside                                          # nothing of the phone layout leaks to wider screens
    assert '.sim-bg-only, .fin-short { display: none; }' in outside              # extra elements hidden on tablets/laptops/desktops
    assert CSS.count('@media') == 1 and CSS.rstrip().endswith('}')


def test_classic_layout_is_kept_for_wider_screens():
    assert 'id="dotIndicators"' in HTML and 'id="footerNavWrap"' in HTML and 'id="prefsBtn"' in HTML
    assert "{{ _('End Exam') }}" in HTML and 'class="fin-long"' in HTML
    assert "isBgSim() ? `${q.id}.` : `#${q.id}.`" in JS
    assert "isBgSim() ? `${idx + 1} / ${totalQuestions}` : `${Object.keys(answers).length} / ${totalQuestions}`" in JS


def test_bg_menu_has_test_name_settings_exit_and_uses_shared_panel():
    menu = HTML.split('id="simMenu"')[1].split('{% endif %}')[0]
    assert '{{ test.title }}' in menu and "{{ _('Settings') }}" in menu and "{{ _('Exit') }}" in menu
    assert '[["openSimSettings"]]' in HTML and '[["toggleSimMenu"]]' in HTML
    assert "togglePrefsPanel('simMenuBtn')" in MENU_JS and 'setTimeout' in MENU_JS    # the existing Reading settings panel
    assert HTML.count("layouts/_reading_prefs_panel.html") == 1                      # one panel, not a second copy


def test_bg_phone_footer_back_finish_continue_without_dots():
    assert 'order: 2' in CSS and 'order: 3' in CSS                                  # Back | Finish | Continue
    assert '#navRow > div:nth-child(2) { display: none; }' in CSS                    # dots hidden on phones
    assert 'height: 52px' in CSS and 'height: 38px' in CSS                           # big Back/Continue, small Finish
    assert 'is-ready' in JS and 'is-ready' in CSS


def test_bg_menu_button_follows_the_four_themes():
    for t in ('dark', 'light', 'sepia', 'ink'):
        assert f'#simContent[data-theme="{t}"] #simMenuBtn' in THEME


def test_bg_font_scale_only_on_phones_and_sliders_still_work():
    assert 'var(--q-font-scale, 1)' in PREFS and 'var(--a-font-scale, 1)' in PREFS
    assert '--q-font-scale' not in _outside_phone_block(CSS)
    assert '12 + qSize * 2' in PREFS


def test_no_inline_handlers_or_style_blocks_added():
    assert 'onclick=' not in HTML.split('<script>')[0]
    assert '<style' not in HTML and 'w-[40px]' not in HTML
