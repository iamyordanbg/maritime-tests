"""BG simulator: slim one-screen layout (header counter/timer/menu, Back-Finish-Continue row), classic layout for the other tests."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / 'app/templates/user/simulator.html').read_text()
JS = (ROOT / 'app/static/js/simulator.js').read_text()
MENU_JS = (ROOT / 'app/static/js/simulator-menu.js').read_text()
CSS = (ROOT / 'app/static/css/simulator-bg.css').read_text()
THEME = (ROOT / 'app/static/css/reading-theme.css').read_text()
PREFS = (ROOT / 'app/static/js/reading-prefs.js').read_text()


def test_bg_layout_only_for_bg_tests():
    assert "{% set is_bg = (test.administration == 'BG') %}" in HTML
    assert HTML.count('{% if is_bg %}') >= 3 and HTML.count('{% else %}') >= 2      # header, footer, menu script
    assert 'data-admin="{{ test.administration or \'\' }}"' in HTML
    assert "dataset.admin === 'BG'" in JS
    assert 'user/_sim_timer.html' in HTML and HTML.count('include "user/_sim_timer.html"') == 2   # one timer markup for both headers


def test_bg_menu_has_test_name_settings_exit_and_uses_shared_panel():
    assert 'id="simMenu"' in HTML and "{{ test.title }}" in HTML.split('id="simMenu"')[1][:300]
    assert "[[\"openSimSettings\"]]" in HTML and "[[\"toggleSimMenu\"]]" in HTML
    assert "{{ _('Settings') }}" in HTML and "{{ _('Exit') }}" in HTML
    assert 'layouts/_reading_prefs_panel.html' in HTML.split('id="simMenu"')[1]            # the existing Reading settings panel
    assert "togglePrefsPanel('simMenuBtn')" in MENU_JS and 'setTimeout' in MENU_JS


def test_bg_footer_back_finish_continue_without_dots():
    bg = HTML.split('<div class="shrink-0 sim-bg-foot">')[1].split('{% else %}')[0]
    assert bg.index('id="btnBack"') < bg.index('id="finishExamBtn"') < bg.index('id="btnNext"')
    assert 'dotIndicators' not in bg
    assert "if (!container) return;" in JS                       # buildDots survives the missing dots
    assert 'height: 52px' in CSS and 'height: 38px' in CSS       # big Back/Continue, small Finish


def test_bg_question_number_counter_and_themes():
    assert "isBgSim ? `${q.id}.` : `#${q.id}.`" in JS
    assert "isBgSim ? `${idx + 1} / ${totalQuestions}`" in JS
    for t in ('dark', 'light', 'sepia', 'ink'):
        assert f'#simContent[data-theme="{t}"] #simMenuBtn' in THEME      # menu button follows the four themes like the old settings button


def test_bg_font_scale_only_on_phones_and_sliders_still_work():
    assert 'var(--q-font-scale, 1)' in PREFS and 'var(--a-font-scale, 1)' in PREFS
    assert '@media (max-width: 767px)' in CSS and '--q-font-scale' in CSS
    assert '12 + qSize * 2' in PREFS                              # slider steps unchanged


def test_no_inline_handlers_or_style_blocks_added():
    assert 'onclick=' not in HTML.split('<script>')[0]
    assert '<style' not in HTML
    assert 'sim-menu-btn' in CSS                                   # no Tailwind arbitrary w-[..]/h-[..] (not in output.css)
    assert 'w-[40px]' not in HTML
