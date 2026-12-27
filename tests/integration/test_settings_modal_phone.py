"""Settings pop-up on phones: e-mail beside the photo, language under the nickname and above "Save", nothing pushed on open."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSS = (ROOT / 'app/static/css/settings-modal.css').read_text(encoding='utf-8')
HTML = (ROOT / 'app/templates/layouts/user_sidebar.html').read_text(encoding='utf-8')


def test_email_is_beside_the_photo():
    assert '<span class="sm-avatar-mail">{{ user.email }}</span>' in HTML
    assert '.sm-avatar-mail { display: none; }' in CSS  # desktop keeps its own e-mail row


def test_language_order_and_open_direction_on_phones():
    assert '#stab-content-general .sm-lang-row { order: 1;' in CSS
    assert '#stab-content-general .sm-footer-bar { order: 2; }' in CSS
    assert '#stab-content-general .lang-pick--row { flex-direction: row;' in CSS
