"""Демото не издава верните отговори: пресяване по списък на разрешените полета (app/services/demo.py)."""
from app.services.demo import DEMO_ANSWER_LIMIT, public_questions

Q = [{'id': 1, 'question': 'Q', 'image': '/qimage/1/1.png', 'has_image': True, 'conflict': {'marked': ['a'], 'column': 'b'}, 'explanation': 'secret',
      'options': [{'letter': 'a', 'text': 'x', 'isCorrect': False, 'has_image': True, 'image': '/qimage/1/9.png', 'correct': True},
                  {'letter': 'b', 'text': 'y', 'isCorrect': True}]}]


def test_correct_answers_and_anything_revealing_them_are_removed():
    out = public_questions(Q)
    assert out == [{'id': 1, 'question': 'Q', 'image': '/qimage/1/1.png', 'has_image': True,
                    'options': [{'letter': 'a', 'text': 'x', 'has_image': True, 'image': '/qimage/1/9.png'}, {'letter': 'b', 'text': 'y'}]}]
    assert 'isCorrect' not in str(out) and 'conflict' not in str(out) and 'secret' not in str(out)


def test_original_questions_are_not_changed_and_limit_is_defined_once():
    public_questions(Q)
    assert Q[0]['options'][1]['isCorrect'] is True and 'conflict' in Q[0]
    assert DEMO_ANSWER_LIMIT == 10
