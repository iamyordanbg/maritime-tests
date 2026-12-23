"""BG simulator: slim one-screen layout on PHONES only (header counter/timer/menu, Back-Finish-Continue row); everything else stays classic."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / 'app/templates/user/simulator.html').read_text()
JS = (ROOT / 'app/static/js/simulator.js').read_text()
MENU_JS = (ROOT / 'app/static/js/simulator-menu.js').read_text() + (ROOT / 'app/static/js/phone-menu.js').read_text()
CSS = (ROOT / 'app/static/css/simulator-bg.css').read_text()
THEME = (ROOT / 'app/static/css/reading-theme.css').read_text()
PREFS = (ROOT / 'app/static/js/reading-prefs.js').read_text()


def test_bg_layout_on_every_screen_size_for_bg_tests_only():
    assert 'data-admin="{{ test.administration or \'\' }}"' in HTML
    assert "{% if test.administration == 'BG' %}" in HTML                       # the menu is rendered for BG tests only
    assert "dataset.admin === 'BG'" in JS and 'function isBgSim() { return isBgTest; }' in JS and 'function isPhoneBg() { return isBgTest && phoneQuery.matches; }' in JS
    assert CSS.count('#simContent') == CSS.count('#simContent[data-admin="BG"]')   # every rule is scoped to BG tests
    assert '.sim-bg-only, .fin-short { display: none; }' in CSS
    assert '@media (max-width: 767px)' in CSS and '@media (min-width: 768px)' in CSS and CSS.count('@media') == 2     # phones / laptops+desktops
    desk = CSS.split('@media (min-width: 768px)')[1]
    assert 'max-width: 960px' in desk and '#finishWrap { order: 2;' in desk and '#btnBack, #simContent[data-admin="BG"] #btnNext { height: 52px;' in desk
    phone = CSS.split('@media (max-width: 767px)')[1].split('@media (min-width: 768px)')[0]
    assert '--q-font-scale: 0.78' in phone and '#finishWrap { display: none !important; }' in phone       # phone-only: scaled fonts, no End Exam button


def test_classic_layout_is_kept_for_wider_screens():
    assert 'id="dotIndicators"' in HTML and 'id="footerNavWrap"' in HTML and 'id="prefsBtn"' in HTML
    assert "{{ _('End Exam') }}" in HTML and 'class="fin-long"' in HTML
    assert "isBgSim() ? `#${q.id}` : `#${q.id}.`" in JS
    assert "`${Object.keys(answers).length} / ${totalQuestions}`" in JS


def test_bg_menu_has_test_name_settings_exit_and_uses_shared_panel():
    menu = HTML.split('id="simMenu"')[1].split('{% endif %}')[0]
    assert "{{ _('Settings') }}" in menu and "{{ _('Exit') }}" in menu
    assert '{{ test.title }}' not in menu and 'sim-menu-name' not in HTML and 'sim-menu-name' not in CSS        # the test name is not in the menu
    assert '[["openSimSettings"]]' in HTML and '[["toggleSimMenu"]]' in HTML
    assert "togglePrefsPanel('simMenuBtn')" in MENU_JS and 'setTimeout' in MENU_JS    # the existing Reading settings panel
    assert HTML.count("layouts/_reading_prefs_panel.html") == 1                      # one panel, not a second copy


def test_bg_phone_footer_only_two_big_arrow_buttons_and_no_finish_button():
    phone = CSS
    assert '#navRow > div { display: none; }' in phone                              # dots hidden on phones
    assert 'height: 68px' in phone and 'font-size: 0' in phone                      # big Back/Continue, arrows only
    assert '#finishWrap { display: none !important; }' in phone                     # Finish is the green counter
    assert 'fin-short' not in phone.split('#finishWrap')[1]


def test_bg_phone_header_timer_left_counter_middle_ready_state_and_confirm_popup():
    phone = CSS
    assert '.sim-hdr-timer { order: 1;' in phone and 'left: 50%' in phone and 'translate(-50%, -50%)' in phone
    ready = phone.split('.sim-hdr-counter.is-ready {')[1].split('}')[0]
    assert 'cursor: pointer' in ready and 'background' not in ready and 'border' not in ready          # the ready counter is not coloured
    assert "counterReady = isBgSim() && Object.keys(answers).length >= totalQuestions" in JS
    assert "' ✓'" in JS and "classList.toggle('is-ready', counterReady)" in JS
    assert 'data-on-click=\'[["onCounterTap"]]\'' in HTML
    assert 'function onCounterTap' in MENU_JS and 'openFinishPrompt()' in MENU_JS and "classList.contains('is-ready')" in MENU_JS


def test_bg_phone_cards_text_is_left_aligned_with_soft_hyphens_and_equal_spacing():
    phone = CSS
    assert '#answersContainer > button { padding: 6px; gap: 6px; border-radius: 12px; }' in phone
    assert '.opt-letter { width: 18px !important;' in phone
    assert 'text-align: left; hyphens: manual; }' in phone and 'justify' not in phone.replace('justify-content', '')   # no stretched spaces
    assert '#simMain { padding: 6px 2px 2px; }' in phone and '#qBox { padding: 8px;' in phone                    # card +4px, +4px under the header
    assert '#qAnswerDivider { margin: 18px 0 !important; }' in phone and '#answersContainer > * + * { margin-top: 8px; }' in phone
    assert '#qBox > div:first-child { min-height: 0 !important; padding: 0 6px; text-align: left;' in phone
    assert 'function shownText' in JS and 'shownText(q.question)' in JS and 'shownText(opt.text)' in JS    # soft hyphens only in the phone layout
    assert 'plainText(q.question)' in JS and 'plainText(opt.text)' in JS                                  # the review shows the plain text
    assert 'hyphens: manual' in CSS        # soft hyphens now work on every screen size (isBgSim() is true for BG tests everywhere)


def test_bg_menu_button_follows_the_four_themes():
    for t in ('dark', 'light', 'white', 'ink'):
        assert f'#simContent[data-theme="{t}"] #simMenuBtn' in THEME


def test_bg_font_scale_only_on_phones_and_sliders_still_work():
    assert 'var(--q-font-scale, 1)' in PREFS and 'var(--a-font-scale, 1)' in PREFS
    assert '--q-font-scale' not in CSS.split('@media (min-width: 768px)')[1] and '--q-font-scale' not in CSS.split('@media (max-width: 767px)')[0]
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
    phone = CSS
    assert '#qNumber { font-size: 16px !important; font-weight: 800; opacity: 0.55;' in phone
    assert '#qNumber, #simContent[data-admin="BG"] #qText { display: inline; }' in phone
    assert '.sim-progress { display: none; }' in phone and 'min-height: 44px' in phone
    assert 'var(--q-img-scale, 0.7)' in phone                      # the Image Size slider still works on phones
    assert 'h-1 sim-progress' in HTML


def test_phone_timer_is_plain_text_in_the_theme_colour_and_red_warning_is_kept():
    phone = CSS
    assert 'background: transparent !important; border: 0 !important;' in phone
    for theme, color in (('light', '#2d2b26'), ('white', '#0a0a0a'), ('ink', '#2b2620')):
        assert f'[data-theme="{theme}"] #timerDisplay.text-amber-400 {{ color: {color} !important; }}' in phone
    assert '#timerDisplay.text-amber-400 { color: #ffffff !important; }' in phone
    assert "text-red-400 font-mono animate-pulse" in JS                    # under 5 minutes it still turns red (class replaced, rule above no longer matches)


def test_phone_header_is_a_card_with_the_same_rounding_as_the_question_card():
    phone = CSS
    hdr = phone.split('> header.sim-hdr {')[1].split('}')[0]
    assert 'margin: 4px 2px 0' in hdr and 'border: 1px solid' in hdr and 'border-radius: 16px' in hdr
    assert 'border-radius: 12px' in phone.split('.sim-bg-only.sim-menu-btn {')[1].split('}')[0]


def test_bg_simulator_laptop_header_is_bigger_and_the_question_card_is_the_classic_one():
    desk = CSS.split('@media (min-width: 768px)')[1]
    assert 'min-height: 64px' in desk and '#timerDisplay { font-size: 20px; }' in desk and '#questionCounter { font-size: 23px; }' in desk
    assert '#qBox { padding: 14px; }' in desk and '#answersContainer > button { padding: 9px 14px; gap: 12px; }' in desk
    assert '#qBox::before' not in desk and 'grid-row' not in desk          # the question is one card with the answers inside, as before


def test_bg_simulator_answers_are_white_cards_with_even_shadows_and_the_counter_is_bold_like_the_clock():
    assert 'background: #ffffff !important' in CSS and '0 -5px 14px -4px rgba(30, 41, 90, 0.22), 0 5px 14px -4px rgba(30, 41, 90, 0.22)' in CSS
    assert '#questionCounter, #simContent[data-admin="BG"] #timerDisplay { font-weight: 700; }' in CSS
    assert '#qNumber { font-size: 16px !important;' in CSS
