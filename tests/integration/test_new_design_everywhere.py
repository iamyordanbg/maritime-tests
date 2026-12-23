"""Every review (/result/<id>: simulator, test, mix) and every solving page use the new simulator design (css/list-new-design.css, class .nd)."""
import json
from pathlib import Path

from app.models.result import TestResult
from tests.integration.test_option_images import _cleanup, _login_admin, _upload

ROOT = Path(__file__).resolve().parents[2]


def _review(db, admin_user, app, test_type):
    c = _login_admin(app, admin_user)
    _upload(c, 'RevSim')
    from app.models.test import Test
    t = Test.query.filter_by(title='RevSim').first()
    r = TestResult(user_id=admin_user.id, test_id=t.id, test_type=test_type, score=1, total=2, percent=50,
                   answers_json=json.dumps({'1': 0, '2': 0}), question_ids_json=json.dumps([1, 2]))
    db.session.add(r); db.session.commit()
    return c.get(f'/result/{r.id}').get_data(as_text=True)


def test_simulator_review_has_the_new_design_marks_and_letters(db, admin_user, app):
    try:
        html = _review(db, admin_user, app, 'simulator')
        assert ' nd"' in html and 'css/list-new-design.css' in html
        assert html.count('class="rr-divider"') == 2 and 'class="rr-qnum"' in html
        assert 'class="rr-letter shrink-0">A<' in html and 'class="rr-letter shrink-0">D<' in html           # letters, not 1) 2)
        assert 'rr-mark-ok' in html and 'rr-mark-bad' in html and 'rr-notice' in html
        assert 'is-correct' in html and 'is-wrong' in html and 'rgba(16,185,129' in html and 'rgba(244,63,94' in html     # the green / red the review always used
    finally:
        _cleanup(db, 'RevSim')


def test_test_and_mix_reviews_use_the_new_design_too(db, admin_user, app):
    for kind in ('test', 'mix'):
        try:
            html = _review(db, admin_user, app, kind)
            assert ' nd"' in html and 'css/list-new-design.css' in html
            assert html.count('class="rr-divider"') == 2 and 'class="rr-letter shrink-0">A<' in html and 'fa-circle-check' in html
        finally:
            _cleanup(db, 'RevSim')


def test_solving_pages_and_all_mistakes_review_use_the_new_design():
    for f in ('test.html', 'all_mistakes_review.html'):
        t = (ROOT / 'app/templates/user' / f).read_text(encoding='utf-8')
        assert 'css/list-new-design.css' in t and ' nd" id="mainContent"' in t and 'rr-qnum' in t and 'rr-divider' in t, f
    js = (ROOT / 'app/static/js/test.js').read_text(encoding='utf-8')          # the progressively added questions have the same markup as the server ones
    assert 'rr-qnum' in js and 'rr-divider' in js and 'rr-answers' in js and 'opt-letter rr-letter font-bold' in js


def test_css_is_scoped_and_header_and_cards_share_the_rounding():
    css = (ROOT / 'app/static/css/list-new-design.css').read_text(encoding='utf-8')
    for line in css.split('}'):
        sel = line.split('{')[0].strip()
        if sel and not sel.startswith(('/*', '@media')) and '/*' not in sel[:2]:
            assert '#mainContent.nd' in sel or sel.startswith('}'), sel                  # nothing leaks to other pages
    assert 'border-radius: 16px' in css.split('[id^="qbox_"] {')[1].split('}')[0]
    assert 'border-radius: 16px' in css.split('.nd-bar > header {')[1].split('}')[0]
    assert '--q-font-scale: 0.78' in css and '--a-font-scale: 0.72' in css


def test_reading_settings_font_sizes_are_scalable_on_the_review_page():
    js = (ROOT / 'app/static/js/reading-prefs.js').read_text(encoding='utf-8')
    assert 'calc(${qPx}px * var(--q-font-scale, 1)) !important; font-family: ${qFont} !important; font-weight: ${qWeight} !important; }\n        #mainContent .opt-label' in js
    assert '#mainContent .opt-label span:last-child { font-size: calc(${aPx}px * var(--a-font-scale, 1))' in js


def test_solving_pages_have_the_phone_header_with_the_shared_menu():
    t = (ROOT / 'app/templates/user/test.html').read_text(encoding='utf-8')
    assert 'id="simMenuBtn"' in t and '[["toggleSimMenu"]]' in t and '[["openSimSettings"]]' in t and 'js/phone-menu.js' in t and 'css/phone-menu.css' in t
    assert 'test-hdr-exit' in t and "test_type == 'all_mistakes'" in t.split('id="simMenu"')[1].split('</div>')[0]      # Shuffle moves into the menu
    css = (ROOT / 'app/static/css/test-page.css').read_text(encoding='utf-8')
    phone = css.split("@media (max-width: 640px)")[1]
    for hidden in ('#backArrowIcon', '.test-hdr-text h1', '.test-hdr-exit', '#prefsBtn', '#submitBtn'):
        assert hidden in phone.split('display: none !important')[0], hidden
    assert 'left: 50%' in phone and 'sim-menu-btn.phone-menu-only' in phone


def test_finish_buttons_show_only_when_every_question_is_answered_and_menu_button_follows_the_themes():
    sim = (ROOT / 'app/static/js/simulator.js').read_text(encoding='utf-8')
    assert "(reviewMode || !allAnswered) ? 'none' : 'block'" in sim
    tj = (ROOT / 'app/static/js/test.js').read_text(encoding='utf-8')
    assert 'bottomCheck' not in tj                                              # the Check button under the last question is always there (pale until all are answered, like before)
    assert 'class="test-bottom-check">' in (ROOT / 'app/templates/user/test.html').read_text(encoding='utf-8')
    assert 'margin-top: 24px !important' in (ROOT / 'app/static/css/list-new-design.css').read_text(encoding='utf-8').split('@media (min-width: 768px)')[1]
    theme = (ROOT / 'app/static/css/reading-theme.css').read_text(encoding='utf-8')
    for t in ('dark', 'light', 'white', 'ink'):
        assert f'#mainContent[data-theme="{t}"] #simMenuBtn' in theme, t


def test_reading_settings_offer_only_light_and_white():
    from app.services.reading_defaults import DEFAULT_THEME, SELECTABLE_THEMES, selectable_theme
    panel = (ROOT / 'app/templates/layouts/_reading_prefs_panel.html').read_text(encoding='utf-8')
    assert 'data-pref-val="light"' in panel and 'data-pref-val="white"' in panel
    assert 'data-pref-val="dark"' not in panel and 'data-pref-val="ink"' not in panel and "_('Dark')" not in panel
    assert SELECTABLE_THEMES == ('light', 'white')
    assert [selectable_theme(t) for t in ('light', 'white', 'dark', 'ink', 'sepia', None)] == ['light', 'white'] + [DEFAULT_THEME] * 4


def test_saved_dark_or_ink_theme_falls_back_and_cannot_be_saved_again(client, db, admin_user):
    from app.models.user import User
    with client.session_transaction() as s:
        s['user_id'] = admin_user.id
    admin_user.pref_theme = 'dark'; db.session.commit()
    assert client.get('/api/test-preferences').get_json()['theme'] == 'white'          # the default (Light)
    client.post('/api/test-preferences', json={'theme': 'ink'})
    assert User.query.get(admin_user.id).pref_theme == 'dark'            # 'ink' was refused, nothing changed
    client.post('/api/test-preferences', json={'theme': 'white'})
    assert User.query.get(admin_user.id).pref_theme == 'white'


def test_theme_buttons_are_named_ink_for_the_warm_one_and_light_for_the_white_one():
    panel = (ROOT / 'app/templates/layouts/_reading_prefs_panel.html').read_text(encoding='utf-8')
    assert 'data-pref-val="light" class="pref-opt-btn py-1.5 rounded-md text-[10px] font-bold border">{{ _(\'Ink\') }}' in panel
    assert 'data-pref-val="white" class="pref-opt-btn py-1.5 rounded-md text-[10px] font-bold border">{{ _(\'Light\') }}' in panel
    from app.services.i18n_bg import BG
    assert BG['Ink'] == 'Мастило' and BG['Light'] == 'Светла'


def test_phone_gap_between_question_cards_is_24px_on_solving_pages_16px_on_reviews():
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[2] / "app" / "static" / "css"
    solving = (root / "test-page.css").read_text(encoding="utf-8")
    shared = (root / "list-new-design.css").read_text(encoding="utf-8")
    assert "main#questionsContainer.solve-main > * + * { margin-top: 24px !important; }" in solving
    # reviews 16px on phones, simulator has its own css
    assert "> main.solve-main > * + * { margin-top: 16px !important; }" in shared


def test_answers_on_all_question_lists_are_white_cards_with_even_shadows_on_every_screen():
    css = (ROOT / 'app/static/css/list-new-design.css').read_text(encoding='utf-8')
    shadow = '0 -5px 14px -4px rgba(30, 41, 90, 0.22), 0 5px 14px -4px rgba(30, 41, 90, 0.22)'
    head = css.split('@media (max-width: 767px)')[0]
    assert shadow in head and '.opt-label:not(.is-correct):not(.is-wrong)' in head and 'background: #ffffff !important' in head   # all sizes
    assert 'margin-top: 10px !important' in css.split('@media (max-width: 767px)')[1].split('@media (min-width: 768px)')[0]
    assert 'margin-top: 12px !important' in css.split('@media (min-width: 768px)')[1]


def test_question_text_is_a_darker_panel_and_its_picture_a_separate_shadowed_tile():
    css = (ROOT / 'app/static/css/list-new-design.css').read_text(encoding='utf-8')
    head = css.split('@media (max-width: 767px)')[0]
    assert '[id^="qbox_"] > p { background: #ececef; border-radius: 14px; padding: 14px; }' in head
    assert '> div:has(> img)' in head and 'justify-content: center' in head and '.rr-divider { display: none; }' in head
    assert 'img:not(.opt-image)' in head and 'padding: 10px' in head


def test_white_question_card_hugs_the_inner_cards_5px_on_phones_8px_on_laptops():
    css = (ROOT / 'app/static/css/list-new-design.css').read_text(encoding='utf-8')
    assert '#mainContent.nd [id^="qbox_"] { border-radius: 16px; padding: 5px; }' in css.split('@media (min-width: 768px)')[0]
    assert '#mainContent.nd [id^="qbox_"] { padding: 8px; }' in css.split('@media (min-width: 768px)')[1]
