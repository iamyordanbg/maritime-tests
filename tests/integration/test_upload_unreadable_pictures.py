"""Качване: EMF снимка се импортира, а снимка, която не може да се прочете, се отчита (не се губи мълчаливо)."""
import struct

from app.models.test import Test, TestImage
from tests.integration.test_option_images import _login_admin
from tests.unit.test_xlsx_pictures import _emf_header, _emf_with_bitmap, _xlsx_with


def _post(c, path, title):
    with open(path, 'rb') as f:
        r = c.post('/admin/tests/upload', data={'file': (f, 'x.xlsx'), 'title': title, 'category': 'deck',
                                                'level': 'Operational Level', 'tonnage': 'over_500', 'administration': 'BG'}, content_type='multipart/form-data')
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()


def _cleanup(db, title):
    for t in Test.query.filter_by(title=title).all():
        TestImage.query.filter_by(test_id=t.id).delete()
        db.session.delete(t)
    db.session.commit()


def test_emf_picture_imported_and_nothing_unreadable(db, admin_user, app, tmp_path):
    c = _login_admin(app, admin_user)
    try:
        d = _post(c, _xlsx_with(tmp_path, 'image1.emf', _emf_with_bitmap()), 'EmfOk')
        assert d['success'] and d['images_expected'] == 1 and d['images_saved'] == 1 and d['images_unreadable'] == 0
        q = Test.query.filter_by(title='EmfOk').one().get_questions()
        assert [x.get('has_image') for x in q] == [None, True] or q[1].get('has_image')      # снимката е на ред 5 -> към втория въпрос
    finally:
        _cleanup(db, 'EmfOk')


def test_vector_only_emf_is_reported_as_unreadable(db, admin_user, app, tmp_path):
    c = _login_admin(app, admin_user)
    try:
        d = _post(c, _xlsx_with(tmp_path, 'image1.emf', _emf_header() + struct.pack('<II', 14, 8)), 'EmfVector')
        assert d['success'] and d['images_expected'] == 0 and d['images_unreadable'] == 1
    finally:
        _cleanup(db, 'EmfVector')


def test_gif_picture_is_imported_as_png_and_response_reports_no_failures(db, admin_user, app, tmp_path):
    import io
    import openpyxl
    from openpyxl.drawing.image import Image as XImg
    from PIL import Image
    buf = io.BytesIO(); Image.new('P', (20, 20), 3).save(buf, 'GIF'); buf.seek(0)
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['ИЗОБРАЖЕНИЕ', 'QUESTION', 'ANSWER_1', 'ANSWER_2'])
    ws.append([None, 'Q with gif', 'a', 'b']); ws['C2'].font = openpyxl.styles.Font(bold=True)
    img = XImg(buf); img.anchor = 'A2'; ws.add_image(img)
    path = tmp_path / 'gif.xlsx'; wb.save(path)
    c = _login_admin(app, admin_user)
    try:
        d = _post(c, str(path), 'GifTest')
        assert d['success'] and d['images_expected'] == 1 and d['images_saved'] == 1 and d['images_failed'] == []
        row = TestImage.query.filter_by(test_id=Test.query.filter_by(title='GifTest').one().id).one()
        assert row.format == 'png'
    finally:
        _cleanup(db, 'GifTest')
