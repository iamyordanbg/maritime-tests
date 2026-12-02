"""Новото демо: страницата няма верни отговори, няма заявка за оценяване, лимитът идва от сървъра."""
import json
import re


def _demo_with_questions(db, demo_test, n=20):
    qs = [{'id': i, 'question': f'Question {i}', 'conflict': {'marked': ['a'], 'column': 'b'},
           'options': [{'letter': c, 'text': f'opt {i}{c}', 'isCorrect': c == 'b'} for c in 'abcd']} for i in range(1, n + 1)]
    demo_test.questions_json = json.dumps(qs)
    demo_test.question_count = n
    db.session.commit()


def test_demo_page_has_no_correct_answers_and_carries_the_limit(db, demo_test, client):
    _demo_with_questions(db, demo_test)
    html = client.get(f'/demo/test/{demo_test.id}').get_data(as_text=True)
    assert 'isCorrect' not in html.split('window.SIMULATOR_DATA')[1].split('</script>')[0]     # данните на въпросите са без верните
    assert '"conflict"' not in html and 'demoLimit: 10' in html
    assert 'js/demo-limit.js' in html
    assert 'showLastSubscribePopup' not in html


def test_demo_has_no_submit_endpoint_anymore(db, demo_test, client):
    assert client.post(f'/demo/test/{demo_test.id}/submit', json={'answers': {'1': 1}}).status_code in (404, 405)


def _data_block(html):
    return html.split('window.TEST_DATA')[1].split('</script>')[0]


def test_every_test_opens_in_test_and_mix_without_correct_answers(db, regular_test, client):
    """regular_test не е демо тест: пак се отваря от Try free demo — Test (по ред) и Mix, без верните отговори."""
    assert not regular_test.is_demo
    _demo_with_questions(db, regular_test)
    for mode in ('test', 'mix'):
        res = client.get(f'/demo/test/{regular_test.id}?mode={mode}')
        assert res.status_code == 200
        html = res.get_data(as_text=True)
        assert 'isCorrect' not in _data_block(html) and '"conflict"' not in html and 'isCorrect' not in html
        assert 'isDemo: true' in html and 'demoLimit: 10' in html and 'js/demo-limit.js' in html
        assert 'href="/demo"' in html                                  # стрелката назад води към демото, не към таблото
        assert ('MIX' in html) == (mode == 'mix')


def test_test_mode_keeps_order_and_mix_shuffles(db, demo_test, client):
    _demo_with_questions(db, demo_test, n=60)
    ids = lambda html: [q['id'] for q in json.loads(re.search(r'allQuestions: (\[.*?\]),\n', html, re.S).group(1))]
    ordered = ids(client.get(f'/demo/test/{demo_test.id}?mode=test').get_data(as_text=True))
    assert ordered == sorted(ordered) and len(ordered) == 60
    mixed = ids(client.get(f'/demo/test/{demo_test.id}?mode=mix').get_data(as_text=True))
    assert sorted(mixed) == ordered and mixed != ordered


def test_unknown_mode_goes_back_to_the_demo_list(db, demo_test, client):
    for mode in ('mistakes', 'all_mistakes', 'whatever'):
        res = client.get(f'/demo/test/{demo_test.id}?mode={mode}')
        assert res.status_code == 302 and res.headers['Location'].endswith('/demo')


def test_demo_test_pages_do_not_load_the_regular_test_submit_or_need_login(client, db, demo_test):
    _demo_with_questions(db, demo_test)
    assert client.get(f'/test/{demo_test.id}').status_code == 302          # обикновеният тест още иска вход
    assert client.get(f'/demo/test/{demo_test.id}?mode=test').status_code == 200
