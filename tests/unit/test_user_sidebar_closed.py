"""Потребителското странично меню е винаги затворено (само иконки) - на сайта и в програмата."""
from pathlib import Path


def test_user_menu_has_nothing_that_opens_it():
    html = Path('app/templates/layouts/user_sidebar.html').read_text(encoding='utf-8')
    js = Path('app/static/js/user_sidebar.js').read_text(encoding='utf-8')
    assert 'data-collapsed="true"' in html and 'sidebarToggleBtn' not in html and 'toggleUserSidebar' not in html + js
    assert 'sidebarCollapsed' not in html + js
