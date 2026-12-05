"""Въпроси без отбелязан верен отговор: качват се, показват се на админа, не се налучкват и не се дават на потребителите."""
import io
import json

import openpyxl
from openpyxl.styles import Font

from app.models.result import TestResult
from app.models.test import Test, TestImage
from app.services.question_review import has_correct, playable, without_correct
from app.services.test_counters import card_counters
from tests.integration.test_option_images import _login_admin


def _xlsx():
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['QUESTION', 'ANSWER_1', 'ANSWER_2'])
    ws.append(['Marked', 'a', 'b']); ws['B2'].font = Font(bold=True)
    ws.append(['Unmarked', 'c', 'd'])
    ws.append(['Marked too', 'e', 'f']); ws['C4'].font = Font(bold=True)
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return buf


def _cleanup(db, title):
    for t in Test.query.filter_by(title=title).all():
        TestResult.query.filter_by(test_id=t.id).delete(); TestImage.query.filter_by(test_id=t.id).delete()
        db.session.delete(t)
    db.session.commit()


def _upload(c, title):
    return c.post('/admin/tests/upload', data={'file': (_xlsx(), 'x.xlsx'), 'title': title, 'category': 'deck',
                                               'level': 'Operational Level', 'tonnage': 'over_500', 'administration': 'BG'}, content_type='multipart/form-data')


def test_helpers():
    qs = [{'id': 1, 'options': [{'isCorrect': True}, {'isCorrect': False}]}, {'id': 2, 'options': [{'isCorrect': False}]}, {'id': 3, 'options': []}]
    assert [has_correct(q) for q in qs] == [True, False, False]
    assert without_correct(qs) == [2, 3] and [q['id'] for q in playable(qs)] == [1]


def test_upload_keeps_unmarked_question_reports_it_and_does_not_guess(db, admin_user, app):
    c = _login_admin(app, admin_user)
    try:
        r = _upload(c, 'NoCorrA')
        d = r.get_json()
        assert r.status_code == 200 and d['total'] == 3 and d['no_correct'] == [{'id': 2, 'row': 3}]
        t = Test.query.filter_by(title='NoCorrA').one()
        qs = t.get_questions()
        assert [q['question'] for q in qs] == ['Marked', 'Unmarked', 'Marked too']
        assert not any(o['isCorrect'] for o in qs[1]['options'])                    # първият отговор не е направен верен
        assert [q['id'] for q in t.get_playable_questions()] == [1, 3]               # на потребителите не се дава
        assert card_counters([t])[t.id]['no_correct'] == 1
        assert 'without correct answer' in c.get('/admin/tests').get_data(as_text=True)
    finally:
        _cleanup(db, 'NoCorrA')


def test_editor_shows_marker_and_saving_never_marks_the_first_answer(db, admin_user, app):
    c = _login_admin(app, admin_user)
    try:
        _upload(c, 'NoCorrB')
        t = Test.query.filter_by(title='NoCorrB').one()
        assert c.get(f'/admin/tests/{t.id}/edit').get_data(as_text=True).count('class="et-nocorrect"') == 1
        qs = t.get_questions()
        assert c.post(f'/admin/tests/{t.id}/questions', json={'questions': qs}).status_code == 200
        assert not any(o['isCorrect'] for o in Test.query.get(t.id).get_questions()[1]['options'])      # остава без верен
        qs[1]['options'][1]['isCorrect'] = True                                                       # админът го отбелязва
        c.post(f'/admin/tests/{t.id}/questions', json={'questions': qs})
        t = Test.query.get(t.id)
        assert [q['id'] for q in t.get_playable_questions()] == [1, 2, 3]
        assert c.get(f'/admin/tests/{t.id}/edit').get_data(as_text=True).count('class="et-nocorrect"') == 0
    finally:
        _cleanup(db, 'NoCorrB')


def test_reported_number_is_the_question_number_shown_in_the_editor_and_preview(db, admin_user, app):
    """Номерът в известието е номерът на въпроса в приложението (редакторът показва „Question N:“), не редът в Excel."""
    import re
    c = _login_admin(app, admin_user)
    try:
        d = _upload(c, 'NoCorrC').get_json()
        t = Test.query.filter_by(title='NoCorrC').one()
        html = c.get(f'/admin/tests/{t.id}/edit').get_data(as_text=True)
        flagged = [m.group(1) for m in re.finditer(r'Question (\d+):</p>\s*<button[^>]*>(?:(?!</button>).)*</button>\s*</div>\s*<p class="et-nocorrect"', html, re.S)]
        assert flagged == [str(n['id']) for n in d['no_correct']] == ['2']          # ред 3 в Excel = въпрос 2 в приложението
        assert d['no_correct'][0]['row'] == 3
        r = c.post('/admin/tests/preview', data={'file': (_xlsx(), 'x.xlsx')}, content_type='multipart/form-data').get_json()
        assert r['sheets'][0]['no_correct'] == [{'id': 2, 'row': 3}]       # списъкът е по лист
    finally:
        _cleanup(db, 'NoCorrC')


def test_editor_header_has_correction_button_first_among_the_action_buttons(db, admin_user, app):
    c = _login_admin(app, admin_user)
    try:
        _upload(c, 'NoCorrD')
        t = Test.query.filter_by(title='NoCorrD').one()
        html = c.get(f'/admin/tests/{t.id}/edit').get_data(as_text=True)
        order = [html.index(i) for i in ('id="et-correction-btn"', 'id="et-demo-btn"', 'id="et-delete-btn"', 'id="et-save-btn"')]
        assert order == sorted(order)                                   # най-вляво, преди Demo / Delete / Save
        assert 'Correction' in html[order[0]:order[1]]
    finally:
        _cleanup(db, 'NoCorrD')
