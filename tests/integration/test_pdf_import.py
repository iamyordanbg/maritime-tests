"""PDF с таблица (Excel -> Print to PDF): въпроси, верен отговор по цвят, снимки в въпроси/отговори, преглед и качване."""
import os

from app.models.result import TestResult
from app.models.test import Test, TestImage
from app.routes.admin_tests_mgmt import parse_xls_colors
from app.services.upload_preview import count_import
from app.utils.images import inject_images, option_image_id
from tests.integration.test_option_images import _login_admin

PDF = os.path.join(os.path.dirname(__file__), '..', 'fixtures', 'table_questions.pdf')


def _cleanup(db, title):
    for t in Test.query.filter_by(title=title).all():
        TestResult.query.filter_by(test_id=t.id).delete()
        TestImage.query.filter_by(test_id=t.id).delete()
        db.session.delete(t)
    db.session.commit()


def test_parse_questions_correct_answers_pictures_and_skips():
    qs = parse_xls_colors(PDF)
    assert [q['question'] for q in qs] == ['Plain question', 'Which figure?', '', 'No marked answer', 'Second page question']
    assert [[o['text'] for o in q['options']] for q in qs][0] == ['first', 'second correct', 'third']
    assert [[o['isCorrect'] for o in q['options']] for q in qs] == [[False, True, False], [False, False, True], [True, False], [False, False], [False, False, True]]
    assert qs[1]['options'][1]['has_image'] and qs[1]['options'][1]['text'] == ''      # отговор само със снимка
    assert qs[2].get('has_image') and not qs[1].get('has_image')                        # въпрос само със снимка
    assert qs.picture_stats == {'question': 1, 'answer': 1} and qs.pictures_in_file == 2
    assert [n['id'] for n in qs.no_correct] == [4]                                      # качен без верен отговор, не налучкан
    assert qs.skipped_count == 1                                                        # само ред с номер, но без въпрос


def test_preview_counts_pictures_and_skipped_rows(db, admin_user, app):
    counts = count_import(parse_xls_colors(PDF))
    assert (counts['questions'], counts['pictures_total'], counts['pictures_unreadable'], counts['questions_skipped']) == (5, 2, 0, 1)
    assert counts['questions_no_correct'] == 1 and counts['no_correct'] == [{'id': 4, 'row': counts['no_correct'][0]['row']}]
    c = _login_admin(app, admin_user)
    with open(PDF, 'rb') as f:
        d = c.post('/admin/tests/preview', data={'file': (f, 'Тест.pdf')}, content_type='multipart/form-data').get_json()
    assert d['success'] and d['questions'] == 5 and d['answer_pictures'] == 1 and d['questions_skipped'] == 1 and d['questions_no_correct'] == 1


def test_upload_saves_images_with_cyrillic_filename(db, admin_user, app):
    c = _login_admin(app, admin_user)
    try:
        with open(PDF, 'rb') as f:
            r = c.post('/admin/tests/upload', data={'file': (f, 'Тест.pdf'), 'title': 'PdfT', 'category': 'deck', 'level': 'Operational Level',
                                                    'tonnage': 'over_500', 'administration': 'BG'}, content_type='multipart/form-data')
        d = r.get_json()
        assert r.status_code == 200 and d['total'] == 5 and d['images_expected'] == d['images_saved'] == 2
        t = Test.query.filter_by(title='PdfT').one()
        assert {i.question_id for i in TestImage.query.filter_by(test_id=t.id).all()} == {3, option_image_id(2, 1)}
        inj = inject_images(t.id, t.get_questions())
        assert inj[2]['image'].startswith(f'/qimage/{t.id}/3.') and inj[1]['options'][1]['image']
        assert c.get(inj[2]['image']).status_code == 200
    finally:
        _cleanup(db, 'PdfT')


def test_upload_rejects_other_types_and_scanned_pdf(db, admin_user, app, tmp_path):
    import io
    c = _login_admin(app, admin_user)
    base = {'title': 'Bad', 'category': 'deck', 'level': 'Operational Level', 'tonnage': 'over_500', 'administration': 'BG'}
    r = c.post('/admin/tests/upload', data={**base, 'file': (io.BytesIO(b'x'), 'a.txt')}, content_type='multipart/form-data')
    assert r.status_code == 400
    r = c.post('/admin/tests/upload', data={**base, 'file': (io.BytesIO(b'%PDF-1.4 broken'), 'a.pdf')}, content_type='multipart/form-data')
    assert r.status_code >= 400 and Test.query.filter_by(title='Bad').count() == 0
