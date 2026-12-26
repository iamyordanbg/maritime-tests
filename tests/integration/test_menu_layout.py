"""Signed-in menus: News/Conventions switched off, "Get the app" -> Windows program page, phone account menu inside the bottom "More" sheet."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

AJAX = {'X-Requested-With': 'XMLHttpRequest'}


def _dash(client, user, app=None, on=False):
    client.post('/login', data={'email': user.email, 'password': 'Test123'}, headers=AJAX)
    if app is not None:
        app.config['MENU_NEWS_AND_CONVENTIONS'] = on
    try:
        return client.get('/dashboard').get_data(as_text=True)
    finally:
        if app is not None:
            app.config['MENU_NEWS_AND_CONVENTIONS'] = False


def _nav(html):
    return html.split('id="userSidebar"')[1].split('id="userMenuPopup"')[0]


def test_news_and_conventions_are_off_in_side_menu_and_phone_sheet(client, db, basic_user):
    html = _dash(client, basic_user)
    assert 'openNewsCenter' not in _nav(html).split('<nav class="sidebar-nav">')[1]
    sheet = html.split('id="mobileMore"')[1].split('</nav>')[0]
    assert 'fa-newspaper' not in sheet and 'fa-users' not in sheet and 'openNewsCenter' not in sheet
    assert 'title="Conventions"' not in html and 'title="News"' not in html
    assert 'id="newsCenterModal"' in html                       # the code stays: only the menu entries are off


def test_news_and_conventions_come_back_with_the_switch(app, client, db, basic_user):
    html = _dash(client, basic_user, app, on=True)
    assert 'title="News"' in html and 'title="Conventions"' in html
    sheet = html.split('id="mobileMore"')[1]
    assert 'fa-newspaper' in sheet and 'fa-users' in sheet


def test_windows_program_is_not_in_the_side_menu_but_behind_get_the_app(client, db, basic_user):
    html = _dash(client, basic_user)
    assert 'title="Windows program"' not in html and 'title="Програма за Windows"' not in html
    popup = html.split('id="userMenuPopup"')[1].split('</div>\n    <div class="border-t')[0]
    assert re.search(r'<a href="/desktop"[^>]*>\s*<div class="sm-tab-icon"><i class="fa-solid fa-desktop"></i></div>\s*Get the app', popup)
    assert 'href="#apps"' not in html


def test_phone_account_menu_button_is_in_the_header_and_the_photo_replaces_its_icon(client, db, basic_user):
    html = _dash(client, basic_user)
    assert 'id="mobileAccount"' not in html and 'mobile-account' not in html
    header = html.split('class="mhdr"')[1].split('</header>')[0]
    assert re.search(r'<button[^>]*class="mhdr-menu"[^>]*data-unread-any', header) and '["@class","#mobileMore","toggle","is-open"]' in header
    assert 'mhdr-burger' in header and 'data-avatar-slot' in header                                        # the three lines + the photo slot in one button
    css = (ROOT / 'app/static/css/mobile-header.css').read_text()
    assert '.mhdr-menu:has(.avatar-img) .mhdr-burger { display: none; }' in css and '.mhdr-menu .mhdr-avatar { display: none; }' in css
    nav = html.split('<nav class="mobile-nav"')[1].split('</nav>')[0]
    assert '<button' not in nav and nav.count('mobile-nav-item') == 4                                    # the bottom bar has only the 4 pages now
    sheet = html.split('id="mobileMore"')[1]
    for marker in ('mobile-more-email', 'openSettingsModal', 'openPlansModal', 'openNotifications', 'openSupportCenter', '/logout', 'href="/desktop"'):
        assert marker in sheet, marker
    assert basic_user.email in sheet


def test_unread_dot_is_on_the_header_menu_button(client, db, basic_user):
    html = _dash(client, basic_user)
    assert 'data-unread-any' not in html.split('<nav class="mobile-nav"')[1].split('</nav>')[0]
    assert '.mhdr-menu.has-unread::after' in (ROOT / 'app/static/css/mobile-header.css').read_text()


def test_dashboard_news_card_is_switched_off_but_comes_back_with_the_switch(app, client, db, basic_user):
    off = _dash(client, basic_user)
    assert 'id="newsWidget"' not in off and 'id="dashNewsFeed"' not in off and 'dash-no-news' in off
    on = _dash(client, basic_user, app, on=False)           # (menu switch stays off)
    app.config['DASHBOARD_NEWS_CARD'] = True
    try:
        html = client.get('/dashboard').get_data(as_text=True)
    finally:
        app.config['DASHBOARD_NEWS_CARD'] = False
    assert 'id="newsWidget"' in html and 'id="dashNewsFeed"' in html and 'dash-no-news' not in html
    js = (ROOT / 'app/static/js/dashboard.js').read_text()
    assert "if (!document.getElementById('dashNewsFeed')) return;" in js          # the script does nothing when the card is off
