"""Admin panel on phones: the side menu is a fixed icon strip (nothing opens), tables carry labels for the card layout, and nothing is inline."""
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


def test_every_admin_page_has_the_icon_strip_without_any_open_button(admin_client):
    for url in PAGES:
        html = admin_client.get(url).get_data(as_text=True)
        assert 'id="adminNavBtn"' not in html and 'id="adminNavOverlay"' not in html and 'class="mobile-nav"' not in html and 'css/mobile-nav.css' not in html, url
        assert 'css/admin-mobile.css' in html and 'js/admin-mobile-nav.js' in html, url
        side = html.split('id="adminSidebar"')[1].split('<!-- Admin Profile Popup -->')[0]
        assert side.count('sidebar-nav-link') >= 9 and 'id="adminMenuBtn"' in side, url          # every entry is there as an icon, plus the account button
        assert ' onclick=' not in side, url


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
    for rule in ('width: 48px', '#adminSidebar .sidebar-label { display: none', '.adm-cards td[data-label]::before', '.adm-stack', '#spBackBtn'):
        assert rule in css, rule
    for gone in ('translateX(-102%)', 'admin-nav-open', 'adm-nav-btn', '.mobile-nav'):
        assert gone not in css, gone                       # no drawer, button or bottom bar any more
    # nothing above the phone media query: the wide-screen menu is not touched by this file
    head = css.split('@media (max-width: 767px)')[0]
    assert '{' not in head.split('*/')[-1]


def test_mobile_js_is_a_shared_file_and_the_strip_never_toggles_on_phones():
    js = (ROOT / 'app/static/js/admin-mobile-nav.js').read_text()
    assert 'function spBackToList' in js and 'toggleAdminNav' not in js
    side = (ROOT / 'app/static/js/admin_sidebar.js').read_text()
    assert "max-width: 767px" in side.split('function toggleAdminSidebar')[1][:200]        # no change of the saved menu state from a phone


def test_header_clock_never_sits_on_the_envelope_on_phones():
    css = (ROOT / 'app/static/css/admin-mobile.css').read_text()
    assert '.ah-clock { position: static' in css and '.ah-date { display: none; }' in css
    assert "className = 'ah-date'" in (ROOT / 'app/static/js/admin_header.js').read_text()
