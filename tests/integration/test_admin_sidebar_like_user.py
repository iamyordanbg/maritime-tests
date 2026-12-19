"""Admin side menu = the user menu: same markup classes and CSS, opens/closes by a click on the lighthouse (mouse) or the chevron (touch tablet),
pushes the page, remembers the state in a cookie. No hover behaviour any more. Phones keep their drawer."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def test_hover_module_is_gone():
    assert not (ROOT / 'app/static/js/sidebar-hover.js').exists()
    assert 'sidebar-hover' not in read('app/templates/layouts/admin_sidebar.html')
    assert 'mouseenter' not in read('app/static/js/admin_sidebar.js')
    assert 'sb-hover' not in read('app/static/css/user-layout.css')


def test_layout_css_is_shared_by_both_menus():
    css = read('app/static/css/user-layout.css')
    assert ':is(#userSidebar, #adminSidebar) { width: 132px; }' in css
    assert ':is(#userSidebar, #adminSidebar)[data-collapsed="true"] { width: 34px; }' in css
    assert ':is(#userSidebar, #adminSidebar):not([data-collapsed="true"]) { width: 170px; }' in css
    admin = read('app/static/css/admin-sidebar.css')
    assert 'width: 132px' not in admin and 'width: 34px' not in admin       # no second copy of the sizes


def test_admin_toggle_is_like_the_user_one():
    js = read('app/static/js/admin_sidebar.js')
    assert "setAttribute('data-collapsed', collapsed)" in js and 'adminSidebarCollapsed=' in js
    assert 'window.location.reload' not in js
    assert "'(max-width: 767px)'" in js                                      # on phones the drawer is used instead


def test_admin_pages_render_the_shared_menu(client, admin_user):
    ajax = {'X-Requested-With': 'XMLHttpRequest'}
    client.post('/login', data={'email': 'admin@test.bg', 'password': 'Admin123'}, headers=ajax)
    html = client.get('/admin').get_data(as_text=True)
    assert 'id="adminSidebar"' in html and 'data-collapsed="false"' in html
    assert 'data-lighthouse-logo' in html and 'js/lighthouse-logo.js' in html
    assert 'sidebar-nav-link' in html and 'sidebar-label' in html and 'sidebar-bottom' in html
    client.set_cookie('adminSidebarCollapsed', 'true')
    html = client.get('/admin').get_data(as_text=True)
    assert 'id="adminSidebar"' in html and 'data-collapsed="true"' in html
    assert 'js/sidebar-hover.js' not in html


def test_user_menu_keeps_its_sizes():
    css = read('app/static/css/user-layout.css')
    assert 'height: 40px' not in css
