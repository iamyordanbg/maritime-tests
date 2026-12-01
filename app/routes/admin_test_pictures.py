"""Admin: ръчна корекция на снимките на въпрос/отговор в готов тест (смяна, махане, преместване). Само HTTP; логиката е в services/question_images."""
from flask import Blueprint, jsonify, request

from app.models.test import Test
from app.services import question_images as qi
from app.services.question_delete import delete_question
from app.utils.decorators import admin_required

admin_test_pictures = Blueprint('admin_test_pictures', __name__, url_prefix='/admin')


def _answer(test, qid):
    return jsonify({'success': True, 'pictures': qi.pictures_of(test, qid)})


def _guard(action):
    try:
        return action()
    except qi.ImageEditError as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@admin_test_pictures.route('/tests/<int:test_id>/questions/<int:qid>/picture', methods=['POST'])
@admin_required
def set_picture(test_id, qid):
    test = Test.query.get_or_404(test_id)
    upload = request.files.get('file')

    def run():
        qi.set_picture(test, qid, request.form.get('target', 'q'), upload.read() if upload else b'')
        return _answer(test, qid)
    return _guard(run)


@admin_test_pictures.route('/tests/<int:test_id>/questions/<int:qid>/picture/remove', methods=['POST'])
@admin_required
def remove_picture(test_id, qid):
    test = Test.query.get_or_404(test_id)
    body = request.get_json(silent=True) or {}

    def run():
        qi.remove_picture(test, qid, body.get('target', 'q'))
        return _answer(test, qid)
    return _guard(run)


@admin_test_pictures.route('/tests/<int:test_id>/questions/<int:qid>/picture/move', methods=['POST'])
@admin_required
def move_picture(test_id, qid):
    test = Test.query.get_or_404(test_id)
    body = request.get_json(silent=True) or {}

    def run():
        qi.move_picture(test, qid, body.get('from', 'q'), body.get('to', 'q'))
        return _answer(test, qid)
    return _guard(run)


@admin_test_pictures.route('/tests/<int:test_id>/questions/<int:qid>/delete', methods=['POST'])
@admin_required
def delete_whole_question(test_id, qid):
    """Маха целия въпрос (с отговорите и снимките му) от теста."""
    test = Test.query.get_or_404(test_id)

    def run():
        return jsonify({'success': True, **delete_question(test, qid)})
    return _guard(run)
