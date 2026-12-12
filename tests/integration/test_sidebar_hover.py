"""Admin side menu: with a mouse it is always collapsed and opens over the page on hover. User menu: with a mouse it opens by a click on the lighthouse and pushes the page. Touch devices keep the toggle."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def test_hover_module_is_admin_only():
    js = read('app/static/js/sidebar-hover.js')
    assert "(hover: hover) and (pointer: fine)" in js and 'mouseenter' in js and 'mouseleave' in js
    assert "getElementById('userSidebar')" not in js and js.count("getElementById('adminSidebar')") == 1
    assert 'sidebar-hover.js' not in read('app/templates/layouts/user_sidebar.html')
    assert 'sidebar-hover.js' in read('app/templates/layouts/admin_sidebar.html')


def test_toggle_buttons_are_hidden_only_for_mouse_devices():
    css = read('app/static/css/user-layout.css')
    block = css.split('@media (hover: hover) and (pointer: fine)')[1].split('}')[0]
    assert '.sidebar-toggle-btn' in block and '#adminSidebarToggleBtn' in block
    assert '.sb-hover' in css and 'z-index: 60' in css


def test_user_toggle_works_by_click_with_a_mouse_and_is_kept_for_touch():
    js = read('app/static/js/user_sidebar.js')
    assert "matchMedia('(hover: hover) and (pointer: fine)').matches" in js and 'if (USER_SIDEBAR_MOUSE) {' in js
    assert 'localStorage.setItem' in js      # the touch behaviour is unchanged


def test_pages_render_with_the_hover_script(client, free_user, admin_user):
    ajax = {'X-Requested-With': 'XMLHttpRequest'}
    client.post('/login', data={'email': 'free@test.bg', 'password': 'Test123'}, headers=ajax)
    assert 'js/sidebar-hover.js' not in client.get('/dashboard').get_data(as_text=True)
    client.get('/logout')
    client.post('/login', data={'email': 'admin@test.bg', 'password': 'Admin123'}, headers=ajax)
    assert 'js/sidebar-hover.js' in client.get('/admin').get_data(as_text=True)


def test_admin_menu_icons_are_20px_for_mouse_only_and_rows_do_not_change_when_it_opens():
    css = read('app/static/css/admin-sidebar.css')
    block = css.split('@media (hover: hover) and (pointer: fine) {')[1].split('\n}')[0]
    assert 'font-size: 20px' in block and 'height: 40px' in block and 'padding: 0 10px' in block
    assert '.admin-avatar' not in block and 'adminSidebarAccountWrap' not in block      # the profile button is untouched
    assert '4 + 10 + 24 + 10 + 4 = 52px' in css                                          # the collapsed width the rows must fill


def test_user_menu_keeps_its_original_sizes_and_only_admin_menu_is_resized():
    css = read('app/static/css/user-layout.css')
    assert '4 + 10 + 24 + 10 + 4 = 52px' not in css and 'height: 40px' not in css
    assert '#userSidebar { width: 132px; }' in css
    admin = read('app/static/css/admin-sidebar.css')
    assert '.admin-st { font-size: 18px; }' in admin
