"""Soft hyphens (U+00AD) in the Bulgarian question and answer texts of the phone simulator.

Browsers hyphenate only when they have a dictionary for the language, and phones often have none for Bulgarian, so long words were never split
and the lines had big gaps. The break places are therefore put in the text on the server (Bulgarian dictionary of Pyphen): the browser breaks
a word there only when it does not fit at the end of a line and shows the hyphen only then. The text is otherwise unchanged.
"""
import re

import pyphen

SOFT_HYPHEN = '\u00ad'
MIN_WORD = 5                                     # shorter words are not split (5: more break places = smaller gaps at the line ends)
_DICT = pyphen.Pyphen(lang='bg_BG', left=2, right=2)   # at least 2 letters stay on each side of a break
_WORD = re.compile(r'[\u0400-\u04ff]{%d,}' % MIN_WORD)       # only words made of Cyrillic letters only (numbers, units and Latin stay as they are)


def soften(text):
    """The text with soft hyphens inside its long Cyrillic words."""
    if not text or not isinstance(text, str):
        return text
    return _WORD.sub(lambda m: _DICT.inserted(m.group(0), SOFT_HYPHEN), text)


def soften_questions(questions):
    """Copy of the questions with soft hyphens in the question and option texts (nothing else is touched)."""
    out = []
    for q in questions:
        q = dict(q)
        q['question'] = soften(q.get('question'))
        q['options'] = [{**o, 'text': soften(o.get('text'))} for o in q.get('options') or ()]
        out.append(q)
    return out
