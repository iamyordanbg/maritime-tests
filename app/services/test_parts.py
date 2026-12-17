"""
app/services/test_parts.py
==========================
Very large tests (thousands of questions) can be solved in 5 parts: 1/5 ... 5/5.

A part is a fixed slice of the test's questions in their stored order, so part 2/5 is always the same
questions. A test is split only when it has at least MIN_QUESTIONS questions - smaller ones are always solved
whole. The chosen part is saved on the result (TestResult.part) and is shown after the test name in History.
Mistakes and All Mistakes read the answers of every result of the test, so mistakes from all parts stay together.
"""
import math

PARTS = 5
MIN_QUESTIONS = 300   # fewest questions a test needs to be offered in parts

# Result types a part can be chosen for (Mistakes and All Mistakes always cover the whole test).
PART_TYPES = ('test', 'mix', 'simulator')


def parts_for(question_count):
    """How many parts a test of this size is offered in: PARTS, or 0 when it is too small to split."""
    return PARTS if (question_count or 0) >= MIN_QUESTIONS else 0


def parse_part(raw, question_count):
    """The part number 1..PARTS from a request value, or None (not given, not a number, out of range, test too small)."""
    if not parts_for(question_count):
        return None
    try:
        part = int(raw)
    except (TypeError, ValueError):
        return None
    return part if 1 <= part <= PARTS else None


def part_slice(questions, part):
    """The questions of one part (questions in stored order); all of them when no part is chosen."""
    if not part:
        return questions
    questions = list(questions)
    size = math.ceil(len(questions) / PARTS)
    return questions[(part - 1) * size: part * size]


def part_label(part):
    """'2/5' for a result of part 2, '' for a whole test."""
    return f'{part}/{PARTS}' if part else ''


def title_with_part(title, part):
    """Test name with the solved part after it: 'Deck General · 2/5'."""
    return f'{title} · {part_label(part)}' if part else title
