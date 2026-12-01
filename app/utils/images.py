"""
Снимки към тестови въпроси.

Две хранилища, преход в движение:
- НОВО (storage='r2'): байтовете живеят в Cloudflare R2, базата пази само
  reference (r2_key). Снимката се сервира с директен redirect към R2
  публичния URL — сървърът дори не пипа байтовете.
- СТАРО (storage='db'): base64 в Postgres TestImage.image_data — както
  преди R2 setup-а. Оставено за обратна съвместимост, докато не се
  мигрират съществуващите записи (виж scripts/migrate_images_to_r2.py).

Ако R2 env variables липсват (R2_ACCOUNT_ID и т.н.), save_test_images()
автоматично пада обратно на 'db' режим — за локална разработка без R2
достъп, без да чупи нищо.
"""
import base64
import time
from app.extensions import db
from app.models.test import TestImage
from app.utils import r2_storage


# Снимките на ОТГОВОРИТЕ се пазят в същата таблица (без промяна на схемата) под резервиран "question_id":
# OPTION_IMAGE_BASE + въпрос * 10 + индекс на отговора (до 10 отговора на въпрос). Реалните номера на въпроси
# са далеч под OPTION_IMAGE_BASE, затова не се пресичат.
OPTION_IMAGE_BASE = 1_000_000


def option_image_id(question_id, option_index):
    return OPTION_IMAGE_BASE + int(question_id) * 10 + int(option_index)


def question_number(image_id):
    """Номерът на въпроса, на който принадлежи снимката (за снимка на отговор — въпросът на отговора)."""
    return (image_id - OPTION_IMAGE_BASE) // 10 if image_id >= OPTION_IMAGE_BASE else image_id


def _image_url(test_id, image_id, row):
    if row.storage == 'r2' and row.r2_key:
        return r2_storage.public_url_for(row.r2_key)
    return f"/qimage/{test_id}/{image_id}.{row.format or 'jpg'}"


def image_url(test_id, image_id):
    """URL на една снимка (въпрос: q['id']; отговор: option_image_id) или None, ако няма такава."""
    row = TestImage.query.filter_by(test_id=test_id, question_id=image_id).first()
    return _image_url(test_id, image_id, row) if row else None


def inject_images(test_id, questions):
    """Добавя URL към снимката на всеки въпрос (has_image=True) и към снимката на всеки отговор (option has_image=True)."""
    rows = TestImage.query.filter_by(test_id=test_id).all()
    by_id = {r.question_id: r for r in rows}

    loaded = 0
    for q in questions:
        if q.get('has_image'):
            row = by_id.get(q['id'])
            if row:
                q['image'] = _image_url(test_id, q['id'], row)
                loaded += 1
        for o_idx, opt in enumerate(q.get('options') or []):
            if isinstance(opt, dict) and opt.get('has_image'):
                image_id = option_image_id(q['id'], o_idx)
                row = by_id.get(image_id)
                if row:
                    opt['image'] = _image_url(test_id, image_id, row)
                    loaded += 1
    print(f"INJECT: Loaded {loaded} images for test {test_id}")
    return questions


R2_UPLOAD_ATTEMPTS = 3   # опити за една снимка преди да се отчете като неуспешна
R2_RETRY_PAUSE = 0.5     # секунди; пауза = R2_RETRY_PAUSE * номер на опита
R2_UPLOAD_WORKERS = 12   # паралелни качвания към R2 (един-по-един 300+ снимки надвишава таймаута на заявката)


def _upload_to_r2_parallel(test_id, images):
    """Качва снимките в R2 паралелно. Връща множеството от question_id, качени успешно."""
    from concurrent.futures import ThreadPoolExecutor

    r2_storage._get_client()   # клиентът се създава ТУК, веднъж — не едновременно от всички нишки

    def one(item):
        q_id, (img_bytes, fmt) = item
        err = None
        for attempt in range(1, R2_UPLOAD_ATTEMPTS + 1):
            try:
                r2_storage.upload_image(test_id, q_id, img_bytes, fmt)
                return q_id, None
            except Exception as e:
                err = e
                if attempt < R2_UPLOAD_ATTEMPTS:
                    time.sleep(R2_RETRY_PAUSE * attempt)
        return q_id, err

    ok = set()
    with ThreadPoolExecutor(max_workers=R2_UPLOAD_WORKERS) as pool:
        for q_id, err in pool.map(one, images):
            if err is None:
                ok.add(q_id)
            else:
                print(f"IMAGES: R2 upload error q{q_id}: {err}")
    return ok


def save_test_images(test_id, images, failed=None):
    """
    Записва/презаписва снимки за даден тест.
    images: списък от (question_id, (raw_bytes, format)) двойки.
    failed: ако е подаден списък — в него се добавят номерата на въпросите, чиято снимка не е записана.

    Ако R2 е конфигуриран — качва в R2 (паралелно), базата пази само reference.
    Иначе (локална разработка без R2) — пада обратно на base64 в Postgres.
    """
    use_r2 = r2_storage.is_r2_configured()
    saved = 0
    uploaded = _upload_to_r2_parallel(test_id, images) if use_r2 else None
    existing_rows = {r.question_id: r for r in TestImage.query.filter_by(test_id=test_id).all()}
    for q_id, payload in images:
        try:
            img_bytes, fmt = payload
            existing = existing_rows.get(q_id)

            if use_r2:
                if q_id not in uploaded:
                    if failed is not None:
                        failed.append(question_number(q_id))
                    continue
                key = r2_storage._key_for(test_id, q_id, fmt)
                if existing:
                    existing.image_data = None
                    existing.format = fmt
                    existing.storage = 'r2'
                    existing.r2_key = key
                else:
                    db.session.add(TestImage(test_id=test_id, question_id=q_id,
                                              image_data=None, format=fmt,
                                              storage='r2', r2_key=key))
            else:
                b64 = base64.b64encode(img_bytes).decode('ascii')
                if existing:
                    existing.image_data = b64
                    existing.format = fmt
                    existing.storage = 'db'
                    existing.r2_key = None
                else:
                    db.session.add(TestImage(test_id=test_id, question_id=q_id,
                                              image_data=b64, format=fmt, storage='db'))
            saved += 1
        except Exception as e:
            print(f"IMAGES: Save error q{q_id}: {e}")
            if failed is not None:
                failed.append(question_number(q_id))
    db.session.commit()
    dest = 'R2' if use_r2 else 'Postgres (R2 is not configured)'
    print(f"IMAGES: Saved {saved}/{len(images)} images to {dest} for test {test_id}")
    return saved


def get_image_bytes(test_id, question_id):
    """Връща (raw_bytes, format) за конкретна снимка от базата (само за
    storage='db' записи — R2 снимките се сервират чрез redirect, не оттук)."""
    row = TestImage.query.filter_by(test_id=test_id, question_id=question_id).first()
    if not row or row.storage == 'r2' or not row.image_data:
        return None
    return base64.b64decode(row.image_data), (row.format or 'jpg')


def remove_test_image_rows(test_id):
    """Маркира за триене DB редовете със снимките на теста (БЕЗ commit) и
    връща списъка (question_id, format) на тези, които са в R2 — те се
    трият от R2 чак след успешния commit (delete_r2_images)."""
    rows = TestImage.query.filter_by(test_id=test_id).all()
    r2_items = [(r.question_id, r.format or 'jpg') for r in rows if r.storage == 'r2']
    TestImage.query.filter_by(test_id=test_id).delete()
    return r2_items


def delete_r2_images(test_id, r2_items):
    """Трие снимките от R2 (best-effort: грешка тук не връща нищо назад)."""
    if r2_items and r2_storage.is_r2_configured():
        try:
            r2_storage.delete_all_for_test(test_id, r2_items)
        except Exception as e:
            print(f"IMAGES: R2 delete error for test {test_id}: {e}")


def delete_test_images(test_id):
    """Изтрива всички снимки на даден тест — и от R2 (ако там са), и от базата."""
    r2_items = remove_test_image_rows(test_id)
    db.session.commit()
    delete_r2_images(test_id, r2_items)


def copy_test_images(src_test_id, dst_test_id):
    """Копира всички снимки (на въпроси и отговори) от един тест към друг. Връща броя копирани.
    В R2 копирането е вътрешно (без теглене) и паралелно — бързо дори за стотици снимки."""
    from concurrent.futures import ThreadPoolExecutor
    rows = TestImage.query.filter_by(test_id=src_test_id).all()
    r2_rows = [r for r in rows if r.storage == 'r2']
    if r2_rows:
        r2_storage._get_client()   # създава се веднъж, преди нишките

    def one(row):
        try:
            return row.question_id, r2_storage.copy_image(src_test_id, dst_test_id, row.question_id, row.format)
        except Exception as e:
            print(f"IMAGES: R2 copy error q{row.question_id}: {e}")
            return row.question_id, None

    copied_keys = {}
    if r2_rows:
        with ThreadPoolExecutor(max_workers=R2_UPLOAD_WORKERS) as pool:
            copied_keys = {q: k for q, k in pool.map(one, r2_rows) if k}

    copied = 0
    for row in rows:
        if row.storage == 'r2':
            key = copied_keys.get(row.question_id)
            if not key:
                continue
            new = TestImage(test_id=dst_test_id, question_id=row.question_id, image_data=None,
                            format=row.format, storage='r2', r2_key=key)
        else:
            new = TestImage(test_id=dst_test_id, question_id=row.question_id, image_data=row.image_data,
                            format=row.format, storage='db')
        db.session.add(new)
        copied += 1
    db.session.commit()
    print(f"IMAGES: Copied {copied}/{len(rows)} images {src_test_id} -> {dst_test_id}")
    return copied
