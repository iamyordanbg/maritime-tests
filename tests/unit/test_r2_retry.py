from app.utils import images as imgs


def test_r2_upload_is_retried_and_failures_are_reported(monkeypatch, app):
    calls = {}

    def fake_upload(test_id, q_id, data, fmt):
        calls[q_id] = calls.get(q_id, 0) + 1
        if q_id == 1 and calls[q_id] < 3:
            raise RuntimeError('temporary')
        if q_id == 2:
            raise RuntimeError('always')

    monkeypatch.setattr(imgs.r2_storage, 'upload_image', fake_upload)
    monkeypatch.setattr(imgs.r2_storage, '_get_client', lambda: None)
    monkeypatch.setattr(imgs, 'R2_RETRY_PAUSE', 0)
    ok = imgs._upload_to_r2_parallel(5, [(1, (b'x', 'png')), (2, (b'y', 'png')), (3, (b'z', 'png'))])
    assert ok == {1, 3} and calls[1] == 3 and calls[2] == imgs.R2_UPLOAD_ATTEMPTS


def test_save_test_images_reports_failed_question_numbers(monkeypatch, db, app):
    from app.models.test import Test, TestImage
    t = Test(title='RetryT', category='deck', level='Operational Level', questions_json='[]', question_count=0)
    db.session.add(t); db.session.commit()
    monkeypatch.setattr(imgs.r2_storage, 'is_r2_configured', lambda: True)
    monkeypatch.setattr(imgs, '_upload_to_r2_parallel', lambda tid, items: {1})
    failed = []
    try:
        saved = imgs.save_test_images(t.id, [(1, (b'a', 'png')), (imgs.option_image_id(7, 2), (b'b', 'png'))], failed)
        assert saved == 1 and failed == [7]
    finally:
        TestImage.query.filter_by(test_id=t.id).delete(); db.session.delete(t); db.session.commit()
