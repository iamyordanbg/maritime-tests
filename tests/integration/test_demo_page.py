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
    assert '"conflict"' not in html and 'demoLimit: 15' in html
    assert 'js/simulator-demo.js' in html
    assert 'showLastSubscribePopup' not in html


def test_demo_has_no_submit_endpoint_anymore(db, demo_test, client):
    assert client.post(f'/demo/test/{demo_test.id}/submit', json={'answers': {'1': 1}}).status_code in (404, 405)
