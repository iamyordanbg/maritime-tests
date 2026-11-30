import json

from app.models.test import Test, TestImage
from app.services.test_image_counts import image_counts_by_test
from tests.integration.test_option_images import _login_admin


def test_admin_tests_page_shows_image_count_per_test(db, admin_user, app):
    qs = [{'id': 1, 'question': 'q', 'options': [{'text': 'a', 'isCorrect': True}]}]
    with_img = Test(title='CounterWith', category='deck', level='Operational Level', questions_json=json.dumps(qs), question_count=1)
    no_img = Test(title='CounterNone', category='engine', level='Operational Level', questions_json=json.dumps(qs), question_count=1)
    db.session.add_all([with_img, no_img]); db.session.commit()
    for qid in (1, 2, 3):
        db.session.add(TestImage(test_id=with_img.id, question_id=qid, format='png', storage='db', image_data='x'))
    db.session.commit()
    try:
        counts = image_counts_by_test()
        assert counts[with_img.id] == 3 and no_img.id not in counts
        html = _login_admin(app, admin_user).get('/admin/tests').get_data(as_text=True)
        row = html[html.index('CounterWith'):]
        assert '>3</span> images' in row[:900]
        row = html[html.index('CounterNone'):]
        assert '>0</span> images' in row[:900]
    finally:
        TestImage.query.filter_by(test_id=with_img.id).delete()
        db.session.delete(with_img); db.session.delete(no_img); db.session.commit()
