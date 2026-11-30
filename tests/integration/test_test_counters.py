import json

from app.models.test import Test, TestImage
from app.services.test_counters import card_counters
from tests.integration.test_option_images import _login_admin

QS = [{'id': i, 'question': f'q{i}', 'options': [{'text': 'a', 'isCorrect': True}]} for i in (1, 2, 3)]


def _mk(db, title, q_up, i_up, images):
    t = Test(title=title, category='deck', level='Operational Level', questions_json=json.dumps(QS),
             question_count=3, questions_at_upload=q_up, images_at_upload=i_up)
    db.session.add(t); db.session.commit()
    for qid in range(1, images + 1):
        db.session.add(TestImage(test_id=t.id, question_id=qid, format='png', storage='db', image_data='x'))
    db.session.commit()
    return t


def _drop(db, *tests):
    for t in tests:
        TestImage.query.filter_by(test_id=t.id).delete(); db.session.delete(t)
    db.session.commit()


def test_counter_states(db):
    ok, lost, old = _mk(db, 'CtrOk', 3, 2, 2), _mk(db, 'CtrLost', 3, 5, 2), _mk(db, 'CtrOld', None, None, 2)
    try:
        c = card_counters([ok, lost, old])
        assert c[ok.id]['questions'] == {'upload': 3, 'now': 3, 'state': 'ok'}
        assert c[ok.id]['images'] == {'upload': 2, 'now': 2, 'state': 'ok'}
        assert c[lost.id]['images'] == {'upload': 5, 'now': 2, 'state': 'diff'}
        assert c[old.id]['questions'] == {'upload': None, 'now': 3, 'state': 'unknown'}
        assert c[old.id]['images']['state'] == 'unknown'
    finally:
        _drop(db, ok, lost, old)


def test_now_follows_edited_questions(db):
    t = _mk(db, 'CtrEdit', 3, 0, 0)
    try:
        t.questions_json = json.dumps(QS[:2]); db.session.commit()
        assert card_counters([t])[t.id]['questions'] == {'upload': 3, 'now': 2, 'state': 'diff'}
    finally:
        _drop(db, t)


def test_unreadable_questions_are_not_invented(db):
    t = _mk(db, 'CtrBad', 3, 0, 0)
    try:
        t.questions_json = 'not json'; db.session.commit()
        assert card_counters([t])[t.id]['questions'] == {'upload': 3, 'now': None, 'state': 'unknown'}
    finally:
        _drop(db, t)


def test_admin_page_renders_pairs_with_colours(db, admin_user, app):
    ok, lost, old = _mk(db, 'PgOk', 3, 2, 2), _mk(db, 'PgLost', 3, 5, 2), _mk(db, 'PgOld', None, None, 2)
    try:
        html = _login_admin(app, admin_user).get('/admin/tests').get_data(as_text=True)
        def row(title): return html[html.index(title):][:1500]
        r = row('PgOk')
        assert 'tt-count-up">3</span> / <span class="tt-count-now tt-count-ok">3</span> questions' in r
        assert 'tt-count-up">2</span> / <span class="tt-count-now tt-count-ok">2</span> images' in r
        assert 'tt-count-up">5</span> / <span class="tt-count-now tt-count-diff">2</span> images' in row('PgLost')
        r = row('PgOld')
        assert 'tt-count-up">N/A</span> / <span class="tt-count-now tt-count-unknown">3</span> questions' in r
    finally:
        _drop(db, ok, lost, old)


def test_upload_records_the_counters_at_upload(db, admin_user, app, tmp_path):
    from tests.integration.test_multi_sheet_upload import _book, _post
    c = _login_admin(app, admin_user)
    r = _post(c, '/admin/tests/upload', _book(tmp_path), title='Rec', category='deck',
              level='Operational Level', sheets=json.dumps([0, 2])).get_json()
    assert r['success']
    try:
        got = {t.title: (t.questions_at_upload, t.images_at_upload) for t in Test.query.filter(Test.title.like('Rec - %')).all()}
        assert got == {'Rec - Първи': (2, 1), 'Rec - Трети': (3, 3)}
        pairs = card_counters(Test.query.filter(Test.title.like('Rec - %')).all())
        assert all(p['questions']['state'] == 'ok' and p['images']['state'] == 'ok' for p in pairs.values())
    finally:
        for t in Test.query.filter(Test.title.like('Rec - %')).all():
            TestImage.query.filter_by(test_id=t.id).delete(); db.session.delete(t)
        db.session.commit()


def test_combined_level_copies_keep_the_upload_counters(db, admin_user, app, tmp_path):
    from app.services.test_levels import BOTH_OPERATIONAL_MANAGEMENT
    from tests.integration.test_multi_sheet_upload import _book, _post
    c = _login_admin(app, admin_user)
    r = _post(c, '/admin/tests/upload', _book(tmp_path), title='Both', category='deck',
              level=BOTH_OPERATIONAL_MANAGEMENT, sheets='[2]').get_json()
    try:
        rows = Test.query.filter(Test.title.like('Both%')).all()
        assert len(rows) >= 2, r
        assert {(t.questions_at_upload, t.images_at_upload) for t in rows} == {(3, 3)}
    finally:
        for t in Test.query.filter(Test.title.like('Both%')).all():
            TestImage.query.filter_by(test_id=t.id).delete(); db.session.delete(t)
        db.session.commit()


def test_columns_are_added_to_an_old_database(app):
    from sqlalchemy import inspect, text
    from app.extensions import db as _db
    from app.services import db_migrations
    with app.app_context():
        with _db.engine.connect() as conn:
            conn.execute(text('ALTER TABLE test DROP COLUMN questions_at_upload'))
            conn.execute(text('ALTER TABLE test DROP COLUMN images_at_upload'))
            conn.commit()
        db_migrations.migrate_db(app)
        cols = [c['name'] for c in inspect(_db.engine).get_columns('test')]
        assert 'questions_at_upload' in cols and 'images_at_upload' in cols
