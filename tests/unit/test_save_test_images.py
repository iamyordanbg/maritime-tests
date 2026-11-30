"""save_test_images: R2 качване паралелно (стотици снимки в една заявка), частични грешки не се записват; DB режимът е същият."""
import json
import time
from app.models.test import Test, TestImage
from app.utils import images as img_mod
from app.utils import r2_storage


def _test(db):
    t = Test(title="Img", level="Operational Level", category="deck", questions_json=json.dumps([]), question_count=0)
    db.session.add(t); db.session.commit()
    return t


def _cleanup(db, t):
    TestImage.query.filter_by(test_id=t.id).delete()
    db.session.delete(t); db.session.commit()


def test_r2_upload_is_parallel_and_records_only_successes(db, monkeypatch):
    t = _test(db)
    calls = []

    def fake_upload(test_id, q_id, data, fmt):
        time.sleep(0.05)
        if q_id == 7:
            raise RuntimeError('boom')
        calls.append(q_id)

    monkeypatch.setattr(r2_storage, 'is_r2_configured', lambda: True)
    monkeypatch.setattr(r2_storage, '_get_client', lambda: None)
    monkeypatch.setattr(r2_storage, 'upload_image', fake_upload)
    monkeypatch.setattr(img_mod, 'R2_RETRY_PAUSE', 0)         # повторните опити на q7 не бива да мерят време
    try:
        items = [(i, (b'x', 'png')) for i in range(1, 61)]
        start = time.time()
        saved = img_mod.save_test_images(t.id, items)
        elapsed = time.time() - start
        assert saved == 59 and len(calls) == 59
        assert elapsed < 60 * 0.05 / 3                       # един-по-един би било >= 3 секунди
        rows = TestImage.query.filter_by(test_id=t.id).all()
        assert len(rows) == 59 and {r.question_id for r in rows} == set(range(1, 61)) - {7}
        assert all(r.storage == 'r2' and r.r2_key for r in rows)
    finally:
        _cleanup(db, t)


def test_db_mode_unchanged_and_overwrites(db, monkeypatch):
    t = _test(db)
    monkeypatch.setattr(r2_storage, 'is_r2_configured', lambda: False)
    try:
        assert img_mod.save_test_images(t.id, [(1, (b'abc', 'jpg')), (2, (b'def', 'png'))]) == 2
        assert img_mod.save_test_images(t.id, [(1, (b'new', 'png'))]) == 1       # презаписва, не дублира
        rows = {r.question_id: r for r in TestImage.query.filter_by(test_id=t.id).all()}
        assert len(rows) == 2 and rows[1].format == 'png' and rows[1].storage == 'db'
    finally:
        _cleanup(db, t)


def test_client_is_created_once_before_threads(db, monkeypatch):
    """Клиентът към R2 се създава в основната нишка преди паралелните качвания (не едновременно от всички нишки)."""
    import threading
    t = _test(db)
    main = threading.current_thread()
    created = []
    monkeypatch.setattr(r2_storage, 'is_r2_configured', lambda: True)
    monkeypatch.setattr(r2_storage, '_get_client', lambda: created.append(threading.current_thread()))
    monkeypatch.setattr(r2_storage, 'upload_image', lambda *a, **k: None)
    try:
        img_mod.save_test_images(t.id, [(i, (b'x', 'png')) for i in range(1, 25)])
        assert created and created[0] is main
    finally:
        _cleanup(db, t)
