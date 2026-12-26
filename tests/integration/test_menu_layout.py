"""Signed-in menus: News/Conventions switched off, "Get the app" -> Windows program page, phone account menu inside the bottom "More" sheet."""
import re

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


def test_phone_account_menu_lives_in_the_more_sheet_and_the_header_icon_opens_it(client, db, basic_user):
    html = _dash(client, basic_user)
    assert 'id="mobileAccount"' not in html and 'mobile-account' not in html
    header = html.split('class="mhdr"')[1].split('</header>')[0]
    assert 'id="mobileUserBtn"' in header and '"#mobileMore","toggle","is-open"' in header
    sheet = html.split('id="mobileMore"')[1]
    for marker in ('mobile-more-email', 'openSettingsModal', 'openPlansModal', 'openNotifications', 'openSupportCenter', '/logout'):
        assert marker in sheet, marker
    assert basic_user.email in sheet
