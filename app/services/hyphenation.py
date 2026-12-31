"""Soft hyphens (U+00AD) in the question and answer texts: Test, Mix, Mistakes, All Mistakes, Simulator and the reviews, on every screen.

Browsers hyphenate only when they have a dictionary for the language, and phones often have none for Bulgarian, so long words were never split
and the lines had big gaps. The break places are therefore put in the text on the server (Pyphen, Bulgarian and English): the browser breaks
a word there only when it does not fit at the end of a line and shows the hyphen only then. The text is otherwise unchanged.
"""
import re
from functools import lru_cache

import pyphen

SOFT_HYPHEN = '\u00ad'
MIN_WORD = 5                                     # shorter words are not split (5: more break places = smaller gaps at the line ends)
_BG = pyphen.Pyphen(lang='bg_BG', left=2, right=2)   # at least 2 letters stay on each side of a break
_EN = pyphen.Pyphen(lang='en_US', left=3, right=3)
# only whole words of letters: Cyrillic ones, and English ones in small letters (the first may be a capital). GMDSS, SOLAS, numbers and units stay as they are
_WORD = re.compile(r'(?<![\w\u0400-\u04ff])(?:[\u0400-\u04ff]{%d,}|[A-Za-z][a-z]{%d,})(?![\w\u0400-\u04ff])' % (MIN_WORD, MIN_WORD + 1))


@lru_cache(maxsize=50_000)
def _split(word):
    return (_EN if word[0].isascii() else _BG).inserted(word, SOFT_HYPHEN)


def soften(text):
    """The text with soft hyphens inside its long words."""
    if not text or not isinstance(text, str):
        return text
    return _WORD.sub(lambda m: _split(m.group(0)), text)


def soften_questions(questions):
    """Copy of the questions with soft hyphens in the question and option texts (nothing else is touched)."""
    out = []
    for q in questions:
        q = dict(q)
        q['question'] = soften(q.get('question'))
        q['options'] = [{**o, 'text': soften(o.get('text'))} if isinstance(o, dict) else soften(o) for o in q.get('options') or ()]
        out.append(q)
    return out


def page_questions(test_id, questions):
    """The questions as every page shows them to the user: with the addresses of their pictures and with soft hyphens."""
    from app.utils.images import inject_images
    return soften_questions(inject_images(test_id, questions))
