"""Списък с тестове: Deck и Engine показват нивото еднакво (синьо, не жълто) и след него тонажа."""
import json
import re

from app.models.test import Test
from tests.integration.test_option_images import _login_admin


def _row(html, title):
    m = re.search(r'id="test_row_\d+"[^>]*>(?:(?!id="test_row_).)*?' + re.escape(title) + r'.*?</span></span>', html, re.S)
    assert m, title
    return m.group(0)


def test_deck_and_engine_rows_show_level_in_blue_with_tonnage(db, admin_user, app):
    qs = json.dumps([{'id': 1, 'question': 'q', 'options': []}])
    db.session.add_all([
        Test(title='DeckBig', category='deck', level='Management Level', tonnage='over_500', questions_json=qs, question_count=1),
        Test(title='EngSmall', category='engine', level='Operational Level', tonnage='up_to_500', questions_json=qs, question_count=1),
        Test(title='EngNone', category='engine', level='Management Level', questions_json=qs, question_count=1),
    ])
    db.session.commit()
    html = _login_admin(app, admin_user).get('/admin/tests').get_data(as_text=True)
    deck, eng, none = _row(html, 'DeckBig'), _row(html, 'EngSmall'), _row(html, 'EngNone')
    assert 'Management Level</span> | <span class="text-blue-400 font-medium tt-tonnage">500 GT or more' in deck
    assert 'Operational Level</span> | <span class="text-blue-400 font-medium tt-tonnage">Up to 500 GT' in eng
    assert 'tt-tonnage">N/A<' in none                                   # няма тонаж -> честно N/A, не измислена стойност
    assert all('text-amber-400 font-medium' not in r for r in (deck, eng, none))   # жълтото е само за „има проблем“
    assert 'fa-bolt text-[14px] text-blue-400' in html and 'fa-bolt text-[14px] text-amber-400' not in html
