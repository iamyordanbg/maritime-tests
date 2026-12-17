"""
app/services/test_parts.py
==========================
Very large tests (thousands of questions) can be solved in parts: the learner picks "Custom" on the dashboard card, chooses how
many parts the test is split into (SPLITS: 2 ... 6) and then which part to solve (1/3, 2/3, 3/3 ...).

A part is a fixed slice of the test's questions in their stored order, so part 2/3 is always the same questions. A test is
offered in parts only when it has at least MIN_QUESTIONS questions - smaller ones are always solved whole. The solved part is
saved on the result (TestResult.part of TestResult.part_of) and shown after the test name in History. Mistakes and All Mistakes
read the answers of every result of the test, so mistakes from all parts stay together.
"""
import math

SPLITS = (2, 3, 4, 5, 6)   # into how many parts a very large test can be split
MIN_QUESTIONS = 300        # fewest questions a test needs to be offered in parts

# Result types a part can be chosen for (Mistakes and All Mistakes always cover the whole test).
PART_TYPES = ('test', 'mix', 'simulator')


def splits_for(question_count):
    """The splits offered for a test of this size: SPLITS, or () when it is too small to split."""
    return SPLITS if (question_count or 0) >= MIN_QUESTIONS else ()


def parse_part(raw_part, raw_of, question_count):
    """(part, of) from the request values, e.g. (2, 3) for part 2/3; (None, None) when not given, not valid, or the test is too small."""
    try:
        part, of = int(raw_part), int(raw_of)
    except (TypeError, ValueError):
        return None, None
    if of in splits_for(question_count) and 1 <= part <= of:
        return part, of
    return None, None


def part_slice(questions, part, of):
    """The questions of part `part` of `of` (questions in stored order); all of them when no part is chosen."""
    if not part:
        return questions
    questions = list(questions)
    size = math.ceil(len(questions) / of)
    return questions[(part - 1) * size: part * size]


def part_label(part, of):
    """'2/3' for a result of part 2 of 3, '' for a whole test."""
    return f'{part}/{of}' if part and of else ''


def title_with_part(title, part, of):
    """Test name with the solved part after it: 'Deck General · 2/3'."""
    return f'{title} · {part_label(part, of)}' if part and of else title
