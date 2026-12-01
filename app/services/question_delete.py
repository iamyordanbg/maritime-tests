"""Ръчно изтриване на цял въпрос от готов тест (напр. заглавен ред, прочетен от PDF като въпрос).

Въпросът изчезва от теста напълно: от questions_json, заедно със снимките му (на въпроса и на отговорите — в базата и в R2).
Останалите въпроси запазват своите id (в резултатите на потребителите отговорите са по id), затова няма преномериране в данните.
Броячите се коригират, за да не показват фалшива разлика „качени ≠ налични“: question_count, questions_at_upload, images_at_upload.
"""
import json

from app.extensions import db
from app.models.test import TestImage
from app.services.question_images import ImageEditError, _drop_r2, _question
from app.utils.images import option_image_id


def _picture_ids(q):
    ids = [q['id']] if q.get('has_image') else []
    for i, o in enumerate(q.get('options') or []):
        if isinstance(o, dict) and o.get('has_image'):
            ids.append(option_image_id(q['id'], i))
    return ids


def delete_question(test, qid):
    """Маха въпроса и снимките му. Връща {'removed_images': n, 'question_count': m}."""
    questions = test.get_questions()
    q = _question(questions, qid)
    if len(questions) <= 1:
        raise ImageEditError('The last question of a test cannot be deleted. Delete the whole test instead.')
    # редовете със снимки: по флаговете и по номерата на този въпрос (за всеки случай и ако флагът липсва)
    ids = set(_picture_ids(q)) | {option_image_id(q['id'], i) for i in range(len(q.get('options') or []))} | {q['id']}
    rows = TestImage.query.filter(TestImage.test_id == test.id, TestImage.question_id.in_(ids)).all()
    r2_items = [(r.question_id, r.format or 'jpg') for r in rows if r.storage == 'r2']
    for r in rows:
        db.session.delete(r)
    remaining = [x for x in questions if x is not q]
    test.questions_json = json.dumps(remaining, ensure_ascii=False)
    test.question_count = len(remaining)
    if test.questions_at_upload is not None:
        test.questions_at_upload = max(test.questions_at_upload - 1, 0)
    if test.images_at_upload is not None:
        test.images_at_upload = max(test.images_at_upload - len(rows), 0)
    db.session.commit()
    for image_id, fmt in r2_items:                     # R2 се чисти след успешния commit; грешка там не връща нищо назад
        _drop_r2(test.id, image_id, fmt)
    return {'removed_images': len(rows), 'question_count': len(remaining)}
