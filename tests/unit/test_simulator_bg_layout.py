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
    assert "isBgSim() ? `#${q.id}` : `#${q.id}.`" in JS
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
    assert 'height: 46px' in CSS and 'height: 36px' in CSS                           # big Back/Continue, small Finish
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


def test_answer_pictures_magnifier_two_by_two_and_bigger_letters():
    oi_js = (ROOT / 'app/static/js/option-image.js').read_text()
    oi_css = (ROOT / 'app/static/css/option-image.css').read_text()
    assert 'class="opt-zoom"' in oi_js and "closest('.opt-zoom')" in oi_js
    assert "addEventListener('click', openZoom, true)" in oi_js            # capture phase: opening the picture never picks the answer
    assert 'toggleLightbox(im.src, im)' in oi_js
    assert "t('Enlarge image')" in oi_js
    assert "container.classList.toggle('has-opt-images'" in JS
    wide = oi_css.split('@media (min-width: 768px)')[1]
    assert 'grid-template-columns: 1fr 1fr' in wide and '#answersContainer.has-opt-images' in wide
    assert '.opt-letter { font-size: 22px; }' in oi_css
    for f in ('simulator.js', 'test.js'):
        src = (ROOT / 'app/static/js' / f).read_text()
        assert 'opt-letter' in src and 'text-[17px] font-black shrink-0' not in src


def test_enlarge_image_text_is_translated():
    from app.services.i18n_bg_js import BG_JS
    assert BG_JS['Enlarge image']


def test_settings_panel_fits_the_visible_screen_and_locks_the_page_behind():
    assert 'window.innerHeight - (r.bottom + 8) - 12' in PREFS                # as tall as the visible screen (not 100vh)
    assert "classList.add('prefs-open')" in PREFS and "classList.remove('prefs-open')" in PREFS
    assert 'html.prefs-open #simMain { overflow: hidden !important;' in THEME
    assert '.prefs-panel { overscroll-behavior: contain;' in THEME
    assert 'closePrefsPanel()' in MENU_JS


def test_phone_question_number_is_inside_the_text_faded_and_spacing_is_tight():
    phone = CSS.split('@media (max-width: 767px)')[1]
    assert '#qNumber { font-size: 13px !important; font-weight: 800; opacity: 0.55;' in phone
    assert '#qNumber, #simContent[data-admin="BG"] #qText { display: inline; }' in phone
    assert '.sim-progress { display: none; }' in phone and 'min-height: 44px' in phone
    assert 'var(--q-img-scale, 0.7)' in phone                      # the Image Size slider still works on phones
    assert 'h-1 sim-progress' in HTML
