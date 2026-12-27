"""Support pop-up: no icons, no type choice, the page's main button in the footer."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'app'
HTML = (ROOT / 'templates/layouts/user_sidebar.html').read_text(encoding='utf-8')
JS = (ROOT / 'static/js/sidebar.js').read_text(encoding='utf-8')
MODAL = HTML.split('id="supportModal"')[1].split('<script')[0]


def test_no_icons_and_no_type_choice():
    assert 'sup-type' not in MODAL and 'fa-headset' not in MODAL
    assert 'setTicketType' not in JS and 'typeIcons' not in JS


def test_send_button_is_in_the_footer():
    assert MODAL.index('id="supportFooter"') < MODAL.index('id="sendTicketBtn"')
