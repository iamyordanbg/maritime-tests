"""Settings pop-up (one layout on every screen): e-mail beside the photo, language under the nickname and above "Save", nothing pushed on open."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSS = (ROOT / 'app/static/css/settings-modal.css').read_text(encoding='utf-8')
HTML = (ROOT / 'app/templates/layouts/user_sidebar.html').read_text(encoding='utf-8')


def test_email_is_beside_the_photo():
    assert '<span class="sm-avatar-mail">{{ user.email }}</span>' in HTML
    assert '.sm-avatar-mail, .sm-actionbar, .sm-action { display: none; }' in CSS


def test_language_order_and_open_direction_on_phones():
    assert '#stab-content-general .sm-lang-row { order: 1;' in CSS
    assert '#stab-content-general .lang-pick--row { flex-direction: row;' in CSS


def test_close_button_is_outside_the_scrolling_area():
    assert HTML.index('class="sm-close-btn"') < HTML.index('id="rightScrollArea"')


def test_delete_account_ends_the_account_page():
    start = HTML.index('id="stab-content-account"')
    assert start < HTML.index('class="sm-delete-bar"') < HTML.index('id="stab-content-privacy"')
    assert 'accountFooter' not in HTML


def test_main_buttons_are_a_bottom_bar_instead_of_log_out():
    assert HTML.index('id="rightScrollArea"') < HTML.index('class="sm-actionbar"')
    assert 'sm-leftnav-footer' not in HTML and 'sm-logout-link' not in HTML
    assert 'sm-action--general" data-on-click=\'[["smSaveProfile"]]\'' in HTML
    assert 'sm-action--account" data-on-click=\'[["smChangePassword"]]\'' in HTML


def test_swipe_between_pages():
    js = (ROOT / 'app/static/js/settings-swipe.js').read_text(encoding='utf-8')
    assert 'showSTab(next)' in js
    assert "js/settings-swipe.js" in HTML


def test_one_layout_everywhere_bottom_left_on_computers():
    assert '@media (max-width: 767px), (max-height: 500px)' not in CSS
    layout = (ROOT / 'app/static/css/user-layout.css').read_text(encoding='utf-8')
    window = (ROOT / 'app/static/css/account-window.css').read_text(encoding='utf-8')
    assert 'body .sm-panel, #supportModal .sup-panel, #notifModal .sup-panel' in window   # one corner for all of them
    assert 'body #userMenuPopup { width: var(--popup-width); height: var(--popup-height); }' in window   # one size
    assert '#settingsModal.sm-list .sm-leftnav-nav { display: flex;' in window and 'flex-direction: column' in window
    assert not re.search(r'font-size: ?(9|10|11|12|13)px', window)
    assert 'body div.user-menu-popup { left: var(--corner-left); }' in layout
    assert '#gift' not in HTML and 'data-notif-dot data-on-click=\'[["openNotifications"]' in HTML
    assert not re.search(r'font-size: ?(9|10|11|12|13)px', CSS)


def test_soft_colour_for_the_main_buttons_of_the_account_pop_ups():
    shared = (ROOT / 'app/static/css/modals-secondary.css').read_text(encoding='utf-8')
    assert '.sup-main-btn, .sm-action, .sup-reply-send { background: #e8effb; color: #1e3a6e;' in shared
    assert '.sm-tab-btn.active::before { background: #e4e7ec; }' in CSS
    assert 'background: #111827' not in CSS


def test_no_form_of_address_and_saving_keeps_the_stored_one(app, db, basic_user):
    assert 'sm-nickInput' not in HTML and 'sidebar-nick' not in HTML
    from app.models.user import User
    with app.app_context():
        db.session.get(User, basic_user.id).nick = 'Capt'
        db.session.commit()
    c = app.test_client()
    with c.session_transaction() as s:
        s['user_id'] = basic_user.id
    c.post('/settings/profile', data={'firstname': 'Ivan', 'lastname': ''})
    with app.app_context():
        assert db.session.get(User, basic_user.id).nick == 'Capt'


def test_wheel_over_the_account_windows_does_not_move_the_page():
    js = (ROOT / 'app/static/js/account-window.js').read_text(encoding='utf-8')
    assert "document.addEventListener('wheel'" in js and '{ passive: false }' in js
    assert 'e.ctrlKey || !isAccountWindow()' in js                       # zoom and phones are left alone
    for window in ('#userMenuPopup', '#settingsModal .sm-panel', '#supportModal .sup-panel', '#notifModal .sup-panel', '#plansModal', '.dl-pop'):
        assert window in js
