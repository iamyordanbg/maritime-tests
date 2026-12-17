"""A very large test in parts: the learner chooses how many parts (2..6) and which one (services/test_parts.py)."""
from app.services.test_parts import SPLITS, MIN_QUESTIONS, splits_for, parse_part, part_slice, part_label, title_with_part


def test_splits_are_2_to_6_and_only_for_large_tests():
    assert SPLITS == (2, 3, 4, 5, 6)
    assert splits_for(MIN_QUESTIONS) == SPLITS
    assert splits_for(MIN_QUESTIONS - 1) == () and splits_for(0) == () and splits_for(None) == ()


def test_parse_part_accepts_a_part_of_an_offered_split():
    assert parse_part('2', '3', 3461) == (2, 3)
    assert parse_part(6, 6, 3461) == (6, 6) and parse_part('1', '2', 400) == (1, 2)
    for bad in [(None, '3'), ('2', None), ('0', '3'), ('4', '3'), ('1', '1'), ('1', '7'), ('x', '3'), ('2', 'y'), ('2.5', '3'), ('', '')]:
        assert parse_part(*bad, 3461) == (None, None), bad
    assert parse_part('2', '3', MIN_QUESTIONS - 1) == (None, None)       # a small test is always solved whole


def test_every_split_covers_every_question_once_in_order():
    for n in (300, 301, 400, 3461):
        qs = list(range(n))
        for of in SPLITS:
            parts = [part_slice(qs, p, of) for p in range(1, of + 1)]
            assert [q for part in parts for q in part] == qs
            assert max(map(len, parts)) - min(map(len, parts)) <= -(-n // of)


def test_no_part_means_the_whole_test():
    qs = list(range(400))
    assert part_slice(qs, None, None) is qs and part_slice(qs, 0, 0) is qs


def test_labels():
    assert part_label(2, 3) == '2/3' and part_label(None, None) == '' and part_label(2, None) == ''
    assert title_with_part('Deck General', 4, 6) == 'Deck General · 4/6' and title_with_part('Deck General', None, None) == 'Deck General'
