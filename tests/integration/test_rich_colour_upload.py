"""End-to-end: файл с оцветен текст вътре в клетката и със шрифтово семейство 34 се брои и качва без „без верен отговор“."""
import json
import os

from app.models.test import Test
from tests.integration.test_option_images import _login_admin
from tests.unit.test_xlsx_rich import _book


def _post(c, url, path, **form):
    with open(path, 'rb') as f:
        return c.post(url, data={'file': (f, 'F4.xlsx'), 'tonnage': 'over_500', 'administration': 'BG', **form}, content_type='multipart/form-data')


def test_preview_and_upload_of_rich_colour_file_with_family_34(db, admin_user, app):
    path = _book({'q1ab': ('rgb="FF1903BD"', 34), 'q2ac': ('rgb="FF00B0F0"', 34), 'q3ad': ('rgb="FF0000FF"', 34)})
    try:
        c = _login_admin(app, admin_user)
        d = _post(c, '/admin/tests/preview', path).get_json()
        assert d['success'] and d['questions'] == 3 and not d.get('no_correct'), d
        r = _post(c, '/admin/tests/upload', path, title='RichColours', category='engine', level='Management Level')
        assert r.status_code == 200 and r.get_json()['success'], r.get_data(as_text=True)
    finally:
        os.remove(path)
    questions = json.loads(Test.query.filter_by(title='RichColours').first().questions_json)
    assert [[o['letter'] for o in q['options'] if o['isCorrect']] for q in questions] == [['b'], ['c'], ['d']]
