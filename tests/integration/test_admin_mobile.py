"""Admin panel on phones: the side menu is a drawer with a button + overlay, tables carry labels for the card layout, and nothing is inline."""
import re
from pathlib import Path
import pytest
from werkzeug.security import generate_password_hash
from app.extensions import db
from app.models import User

ROOT = Path(__file__).resolve().parents[2]
PAGES = ['/admin', '/admin/users', '/admin/tests', '/admin/demo', '/admin/promos', '/admin/reviews', '/admin/signals', '/admin/ads', '/admin/announcements']


@pytest.fixture
def admin_client(app):
    with app.app_context():
        a = User(name="Adm Mobile", email="adm-mobile@test.bg", password=generate_password_hash("Test123"), plan="free",
                 is_active=False, email_verified=True, is_admin=True)
        db.session.add(a); db.session.commit(); uid = a.id
    c = app.test_client()
    with c.session_transaction() as s:
        s['user_id'] = uid; s['is_admin'] = True
    yield c
    with app.app_context():
        User.query.filter_by(id=uid).delete(synchronize_session=False); db.session.commit()


def test_every_admin_page_has_the_drawer_button_overlay_and_assets(admin_client):
    for url in PAGES:
        html = admin_client.get(url).get_data(as_text=True)
        assert 'id="adminNavBtn"' in html and 'id="adminNavOverlay"' in html, url
        assert 'css/admin-mobile.css' in html and 'js/admin-mobile-nav.js' in html, url
        assert 'data-on-click=\'[["toggleAdminNav"]]\'' in html and 'data-on-click=\'[["closeAdminNav"]]\'' in html, url
        assert ' onclick=' not in html.split('id="adminNavBtn"')[1][:400], url


def test_tables_are_card_ready_with_labels(admin_client):
    for name, url, labels in (('users', '/admin/users', ('Last seen', 'Promo code', 'Tests', 'Avg. time', 'Registered', 'Status')),
                              ('promos', '/admin/promos', ('Holder', 'Paid on', 'Valid until')),
                              ('ads', '/admin/ads', ('Impressions', 'Clicks')),
                              ('demo', '/admin/demo', ('Department', 'Level', 'Questions')),
                              ('dashboard', '/admin', ('Plan', 'Duration', 'Result'))):
        assert 'adm-cards' in admin_client.get(url).get_data(as_text=True), url
        src = (ROOT / 'app/templates/admin' / (name + '.html')).read_text()   # rows exist only when there is data: check the row template
        for label in labels:
            assert 'data-label="%s"' % label in src, (name, label)


def test_mobile_css_rules_exist_and_desktop_is_untouched():
    css = (ROOT / 'app/static/css/admin-mobile.css').read_text()
    assert '@media (max-width: 767px)' in css
    for rule in ('translateX(-102%)', 'html.admin-nav-open #adminSidebar', '.adm-cards td[data-label]::before', '.adm-stack', '#spBackBtn'):
        assert rule in css, rule
    # the button/overlay are hidden by default (desktop), only the phone media query shows them
    head = css.split('@media (max-width: 767px)')[0]
    assert '.adm-nav-btn, .adm-nav-overlay { display: none; }' in head


def test_mobile_js_is_a_shared_file_with_the_menu_functions():
    js = (ROOT / 'app/static/js/admin-mobile-nav.js').read_text()
    for fn in ('function toggleAdminNav', 'function closeAdminNav', 'function spBackToList'):
        assert fn in js
