"""Колоната „Category“ на PDF файла става етикет INT/INL, INL или INT на въпроса - само за тест на MA USA."""
import json

from app.models.test import Test
from app.services.question_tag import apply_category_tags, tag_from_category
from tests.integration.test_option_images import _login_admin
from tests.unit.pdf_fixture import make_pdf

A = ['first', 'second', 'third', 'fourth']
HEAD = [['No', 'Category', 'Question', 'Answer A', 'Answer B', 'Answer C', 'Answer D'],
        ['1', 'BOTH INTERNATIONAL & INLAND', 'Both modes question', *A],
        ['2', 'INLAND ONLY', 'Inland question', *A],
        ['3', 'INTERNATIONAL ONLY', 'International question', *A],
        ['4', '', 'No category question', *A]]


def _pdf(tmp_path, header='Category'):
    rows = [list(r) for r in HEAD]
    rows[0][1] = header
    for r in rows[1:]:
        r[4] = (r[4], 'bold')                      # a correct answer in every row
    p = tmp_path / 'us.pdf'
    p.write_bytes(make_pdf(rows))
    return p


def _upload(c, path, administration, title):
    with open(path, 'rb') as f:
        return c.post('/admin/tests/upload', data={'file': (f, 'us.pdf'), 'tonnage': 'over_500', 'administration': administration,
                                                   'title': title, 'category': 'deck', 'level': 'Operational Level',
                                                   'exam_codes': '["ONC01"]' if administration == 'US' else ''},
                      content_type='multipart/form-data')


def test_tag_from_category_text():
    assert tag_from_category('BOTH INTERNATIONAL & INLAND') == 'INT/INL'
    assert tag_from_category('INLAND ONLY') == 'INL' and tag_from_category('INTERNATIONAL ONLY') == 'INT'
    assert tag_from_category('') is None and tag_from_category(None) is None and tag_from_category('Mechanics') is None


def test_apply_category_tags_only_for_ma_usa_and_always_drops_the_raw_category():
    qs = [{'id': 1, 'question': 'Q', 'category': 'INLAND ONLY', 'options': []}]
    assert apply_category_tags(qs, 'US')[0]['tag'] == 'INL' and 'category' not in apply_category_tags(qs, 'US')[0]
    bg = apply_category_tags(qs, 'BG')[0]
    assert 'tag' not in bg and 'category' not in bg and qs[0]['category'] == 'INLAND ONLY'


def test_us_upload_stores_the_tags_and_a_bulgarian_upload_does_not(db, admin_user, app, tmp_path):
    c = _login_admin(app, admin_user)
    assert _upload(c, _pdf(tmp_path), 'US', 'USTAG').get_json()['success']
    assert _upload(c, _pdf(tmp_path), 'BG', 'BGTAG').get_json()['success']
    us = json.loads(Test.query.filter_by(title='USTAG').first().questions_json)
    assert [q.get('tag') for q in us] == ['INT/INL', 'INL', 'INT', None] and all('category' not in q for q in us)
    assert [q['question'] for q in us][0] == 'Both modes question'                    # the text stays clean
    bg = json.loads(Test.query.filter_by(title='BGTAG').first().questions_json)
    assert all('tag' not in q and 'category' not in q for q in bg)


def test_other_category_header_is_not_read_and_the_test_page_shows_the_tag(db, admin_user, app, tmp_path, client):
    c = _login_admin(app, admin_user)
    assert _upload(c, _pdf(tmp_path, header='Competence'), 'US', 'USCOMP').get_json()['success']
    assert all('tag' not in q for q in json.loads(Test.query.filter_by(title='USCOMP').first().questions_json))
    t = Test.query.filter_by(title='USTAG').first() or Test.query.filter_by(title='USCOMP').first()
    t.questions_json = json.dumps([{'id': 1, 'question': 'Both modes question', 'tag': 'INT/INL',
                                    'options': [{'letter': x, 'text': x, 'isCorrect': x == 'a'} for x in 'abcd']}])
    t.is_demo = True
    db.session.commit()
    html = client.get(f'/demo/test/{t.id}?mode=test').get_data(as_text=True)
    assert '<span class="q-tag" data-tip="International and Inland" aria-label="International and Inland" tabindex="0">INT/INL</span>Both modes question' in html


def test_editing_a_question_keeps_its_tag(db, admin_user, app):
    c = _login_admin(app, admin_user)
    qs = [{'id': 1, 'question': 'Old text', 'tag': 'INL', 'options': [{'letter': x, 'text': x, 'isCorrect': x == 'a'} for x in 'abcd']}]
    t = Test(title='EDITTAG', category='deck', level='Operational Level', administration='US', questions_json=json.dumps(qs), question_count=1)
    db.session.add(t)
    db.session.commit()
    edited = [{'id': 1, 'question': 'New text', 'options': qs[0]['options']}]          # the editor does not carry the tag
    r = c.post(f'/admin/tests/{t.id}/questions', json={'questions': edited})
    assert r.status_code == 200, r.get_data(as_text=True)
    saved = json.loads(Test.query.get(t.id).questions_json)[0]
    assert saved['question'] == 'New text' and saved['tag'] == 'INL'
