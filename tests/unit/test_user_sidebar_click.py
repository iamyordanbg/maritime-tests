"""Потребителското меню (мишка): отваря се само с клик на фара и избутва страницата; hover остава само за админ менюто."""
from pathlib import Path

JS = Path('app/static/js')


def test_hover_script_is_admin_only():
    src = (JS / 'sidebar-hover.js').read_text(encoding='utf-8')
    assert 'userSidebar' not in src and 'adminSidebar' in src


def test_user_menu_toggles_by_click_with_mouse():
    src = (JS / 'user_sidebar.js').read_text(encoding='utf-8')
    assert 'USER_SIDEBAR_MOUSE' in src and "setAttribute('data-collapsed', collapsed)" in src
    assert 'sb-hover' not in src
