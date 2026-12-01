"""Ръчна корекция на снимките на въпрос/отговор в ГОТОВ тест (след качване от файл): смяна, махане, преместване.

Снимката на въпроса е записана под q['id'], а снимката на отговор — под option_image_id(q['id'], индекс) (виж app/utils/images.py).
Заедно със записа в TestImage (и в R2) се пази и флагът has_image на въпроса/отговора в questions_json — тук се пазят в съгласие.
target е 'q' (въпросът) или индекс на отговор (0, 1, ...). Грешките, които са за админа, са ImageEditError със съобщение.
"""
import json

from PIL import Image
import io

from app.extensions import db
from app.models.test import TestImage
from app.services.image_format import prepare_image
from app.utils import r2_storage
from app.utils.images import image_url, option_image_id, save_test_images

MAX_PICTURE_BYTES = 10 * 1024 * 1024        # технически предел на качена снимка


class ImageEditError(Exception):
    """Грешка, чието съобщение се показва на админа."""


def _question(questions, qid):
    q = next((x for x in questions if x.get('id') == qid), None)
    if q is None:
        raise ImageEditError('Question not found.')
    return q


def _target(q, target):
    """(image_id, обект с флага has_image) за 'q' или индекс на отговор."""
    if target == 'q':
        return q['id'], q
    try:
        idx = int(target)
    except (TypeError, ValueError):
        raise ImageEditError('Unknown place for the picture.')
    options = q.get('options') or []
    if not 0 <= idx < len(options) or not isinstance(options[idx], dict):
        raise ImageEditError('Answer not found.')
    return option_image_id(q['id'], idx), options[idx]


def _row(test_id, image_id):
    return TestImage.query.filter_by(test_id=test_id, question_id=image_id).first()


def _set_flag(holder, on):
    if on:
        holder['has_image'] = True
    else:
        holder.pop('has_image', None)


def _save_questions(test, questions):
    test.questions_json = json.dumps(questions, ensure_ascii=False)
    db.session.commit()


def _drop_r2(test_id, image_id, fmt):
    try:
        r2_storage.delete_image(test_id, image_id, fmt or 'jpg')
    except Exception as e:                       # най-много остава излишен файл в R2; въпросът вече е коректен
        print(f"IMAGES: R2 delete error {test_id}/{image_id}: {e}")


def pictures_of(test, qid):
    """{'q': url|None, 'options': [url|None, ...]} за един въпрос — за обновяване на редактора."""
    q = _question(test.get_questions(), qid)
    return {'q': image_url(test.id, q['id']) if q.get('has_image') else None,
            'options': [image_url(test.id, option_image_id(q['id'], i)) if isinstance(o, dict) and o.get('has_image') else None
                        for i, o in enumerate(q.get('options') or [])]}


def set_picture(test, qid, target, data):
    """Слага (или сменя) снимката на въпроса/отговора."""
    if not data:
        raise ImageEditError('No picture was chosen.')
    if len(data) > MAX_PICTURE_BYTES:
        raise ImageEditError(f'The picture is too big (more than {MAX_PICTURE_BYTES // (1024 * 1024)} MB).')
    try:
        Image.open(io.BytesIO(data)).verify()
    except Exception:
        raise ImageEditError('This file is not a picture.')
    questions = test.get_questions()
    q = _question(questions, qid)
    image_id, holder = _target(q, target)
    payload = prepare_image(data)
    old = _row(test.id, image_id)
    old_r2 = (old.format, old.storage) if old else None
    failed = []
    save_test_images(test.id, [(image_id, payload)], failed)
    if failed:
        raise ImageEditError('The picture could not be stored. Nothing was changed.')
    if old_r2 and old_r2[1] == 'r2' and old_r2[0] != payload[1]:
        _drop_r2(test.id, image_id, old_r2[0])           # смяна на формат = друг ключ; старият файл вече не е нужен
    _set_flag(holder, True)
    _save_questions(test, questions)


def remove_picture(test, qid, target):
    """Маха снимката на въпроса/отговора (от базата и от R2)."""
    questions = test.get_questions()
    q = _question(questions, qid)
    image_id, holder = _target(q, target)
    row = _row(test.id, image_id)
    r2_item = (row.format, row.storage) if row else None
    if row:
        db.session.delete(row)
    _set_flag(holder, False)
    _save_questions(test, questions)
    if r2_item and r2_item[1] == 'r2':
        _drop_r2(test.id, image_id, r2_item[0])


def move_picture(test, qid, source, destination):
    """Мести снимката от въпроса към отговор, от отговор към въпроса или към друг отговор на същия въпрос.
    Ако на новото място вече има снимка, не се презаписва — админът първо я маха."""
    questions = test.get_questions()
    q = _question(questions, qid)
    from_id, from_holder = _target(q, source)
    to_id, to_holder = _target(q, destination)
    if from_id == to_id:
        raise ImageEditError('The picture is already there.')
    row = _row(test.id, from_id)
    if row is None:
        raise ImageEditError('There is no picture to move.')
    if _row(test.id, to_id) is not None or to_holder.get('has_image'):
        raise ImageEditError('The place you chose already has a picture. Remove it first, then move this one.')
    if row.storage == 'r2':
        try:
            row.r2_key = r2_storage.move_image(test.id, from_id, to_id, row.format or 'jpg')
        except Exception as e:
            print(f"IMAGES: R2 move error {test.id} {from_id}->{to_id}: {e}")
            raise ImageEditError('The picture could not be moved. Nothing was changed.')
    row.question_id = to_id
    _set_flag(from_holder, False)
    _set_flag(to_holder, True)
    _save_questions(test, questions)
