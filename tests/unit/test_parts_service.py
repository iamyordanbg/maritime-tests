"""Parts 1/5 ... 5/5 of a very large test (services/test_parts.py)."""
from app.services.test_parts import PARTS, MIN_QUESTIONS, parts_for, parse_part, part_slice, part_label, title_with_part


def test_only_large_tests_are_offered_in_parts():
    assert parts_for(MIN_QUESTIONS) == PARTS == 5
    assert parts_for(MIN_QUESTIONS - 1) == 0 and parts_for(0) == 0 and parts_for(None) == 0


def test_parse_part_accepts_only_1_to_5_for_a_large_test():
    assert [parse_part(x, 3461) for x in ('1', '2', '5', 3)] == [1, 2, 5, 3]
    assert [parse_part(x, 3461) for x in (None, '', '0', '6', '-1', 'x', '2.5')] == [None] * 7
    assert parse_part('2', MIN_QUESTIONS - 1) is None        # a small test is always solved whole


def test_the_five_parts_cover_every_question_once_in_order():
    for n in (300, 301, 303, 3461):
        qs = list(range(n))
        parts = [part_slice(qs, p) for p in range(1, PARTS + 1)]
        assert [q for part in parts for q in part] == qs
        assert max(map(len, parts)) - min(map(len, parts)) <= -(-n // PARTS) and all(parts)


def test_no_part_means_the_whole_test():
    qs = list(range(400))
    assert part_slice(qs, None) is qs and part_slice(qs, 0) is qs


def test_labels():
    assert part_label(2) == '2/5' and part_label(None) == ''
    assert title_with_part('Deck General', 4) == 'Deck General · 4/5' and title_with_part('Deck General', None) == 'Deck General'
