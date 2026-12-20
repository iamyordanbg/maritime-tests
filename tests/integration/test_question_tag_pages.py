"""Значката INL / INT пред въпроса се вижда на страницата на теста само за USCG, и е опция в импорта."""
import json


def _us_test(db, administration='US'):
    from app.models.test import Test
    qs = [{'id': 1, 'question': '[INT/INL] A vessel must proceed at a safe speed?',
           'options': [{'letter': c, 'text': f'o{c}', 'isCorrect': c == 'a'} for c in 'abcd']}]
    t = Test(title='Rules US', category='deck', level='Operational Level', administration=administration,
             questions_json=json.dumps(qs), question_count=1, is_demo=True)
    db.session.add(t)
    db.session.commit()
    return t


def test_demo_page_shows_the_tag_for_ma_usa(db, client):
    t = _us_test(db)
    html = client.get(f'/demo/test/{t.id}?mode=test').get_data(as_text=True)
    assert '>INT/INL</span>A vessel must proceed' in html and 'data-tip="International and Inland"' in html
    assert '[INT/INL]' not in html.split('window.TEST_DATA')[1].split('</script>')[0]      # the text in the data is clean
    assert '"tag": "INT/INL"' in html or '"tag":"INT/INL"' in html


def test_bulgarian_test_is_not_tagged(db, client):
    t = _us_test(db, 'BG')
    html = client.get(f'/demo/test/{t.id}?mode=test').get_data(as_text=True)
    assert 'class="q-tag"' not in html and '[INT/INL] A vessel' in html


def test_import_popup_offers_ma_usa(client, admin_user):
    with client.session_transaction() as s:
        s['user_id'] = admin_user.id; s['is_admin'] = True
    html = client.get('/admin/tests').get_data(as_text=True)
    assert '<option value="US">US — USCG</option>' in html or '<option value="US"' in html and 'USCG' in html


def test_tag_style_and_shared_js_exist():
    root = __import__('pathlib').Path(__file__).resolve().parents[2] / 'app' / 'static'
    assert '.q-tag' in (root / 'css' / 'reading-theme.css').read_text()
    assert 'function qTextHtml' in (root / 'js' / 'common.js').read_text()
