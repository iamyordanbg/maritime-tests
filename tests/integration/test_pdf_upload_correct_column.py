"""End-to-end: PDF с колона „Correct answer“ и удебелени отговори — преглед и качване през реалните маршрути."""
import json

from app.models.test import Test
from tests.integration.test_option_images import _login_admin
from tests.unit.pdf_fixture import HEADER, make_pdf, question

A = ['first', 'second', 'third', 'fourth']


def _pdf(tmp_path):
    rows = HEADER + [question(1, 'Bold agrees', A, '3', (None, None, 'bold', None)),
                     question(2, 'Column only', A, '2'),
                     question(3, 'Bold differs', A, '1', (None, 'bold', None, None))]
    p = tmp_path / 'eoow.pdf'
    p.write_bytes(make_pdf(rows))
    return p


def _post(c, url, path, **form):
    with open(path, 'rb') as f:
        return c.post(url, data={'file': (f, 'eoow.pdf'), 'tonnage': 'over_500', 'administration': 'BG', **form}, content_type='multipart/form-data')


def test_preview_and_upload_use_bold_and_the_correct_column(db, admin_user, app, tmp_path):
    c = _login_admin(app, admin_user)
    d = _post(c, '/admin/tests/preview', _pdf(tmp_path)).get_json()
    assert d['success'] and d['questions'] == 3 and d['questions_no_correct'] == 0
    sheet = d['sheets'][0]                                                       # подробностите по лист (както ги чете прегледът в браузъра)
    assert d['questions_conflicts'] == 1 and sheet['conflicts'] == [{'id': 3, 'row': 6, 'marked': ['b'], 'column': 'a'}]
    r = _post(c, '/admin/tests/upload', _pdf(tmp_path), title='EOOW', category='deck', level='Operational Level')
    body = r.get_json()
    assert r.status_code == 200 and body['success'], r.get_data(as_text=True)
    assert body['conflicts'] == sheet['conflicts']                                   # известието идва и след качването
    questions = json.loads(Test.query.filter_by(title='EOOW').first().questions_json)
    assert [len(q['options']) for q in questions] == [4, 4, 4]                   # колоната „Correct answer“ не е 5-и отговор
    assert [[o['letter'] for o in q['options'] if o['isCorrect']] for q in questions] == [['c'], ['b'], ['b']]


def test_category_column_pdf_with_pictures_end_to_end(db, admin_user, app, tmp_path):
    from app.models.test import TestImage
    from tests.unit.pdf_fixture import CATEGORY_HEADER, category_question
    rows = CATEGORY_HEADER + [category_question(1, 'Mechanics', 'Q one', A, (None, 'bold', None, None)),
                              category_question(2, '', 'Q two', A, (None, None, 'bold', None)),
                              ['3', '', '', '', '', '', ''],                      # празен ред — не е грешка
                              category_question(4, '', 'Q four', A, ('bold', None, None, None))]
    path = tmp_path / 'category.pdf'
    path.write_bytes(make_pdf(rows, images=[(3, 2)]))
    c = _login_admin(app, admin_user)
    d = _post(c, '/admin/tests/preview', path).get_json()
    assert d['success'] and d['questions'] == 3 and d['question_pictures'] == 1
    assert d['questions_skipped'] == 0 and d['questions_no_correct'] == 0 and d['pictures_unreadable'] == 0
    r = _post(c, '/admin/tests/upload', path, title='Category', category='deck', level='Management Level')
    assert r.status_code == 200 and r.get_json()['success'], r.get_data(as_text=True)
    t = Test.query.filter_by(title='Category').first()
    questions = json.loads(t.questions_json)
    assert [q['question'] for q in questions] == ['Q one', 'Q two', 'Q four']
    assert [[o['letter'] for o in q['options'] if o['isCorrect']] for q in questions] == [['b'], ['c'], ['a']]
    assert [bool(q.get('has_image')) for q in questions] == [False, True, False]
    assert TestImage.query.filter_by(test_id=t.id).count() == 1
