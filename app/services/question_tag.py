"""Етикет на режима пред въпроса (INL / INT / INT/INL) за администрациите, които го ползват (services/administration.py).

В банката етикетът е първото нещо в текста на въпроса: "[INL] Which light(s) ...". Тук се отделя в собствено поле `tag`,
за да го рисува интерфейсът като малка значка (css/reading-theme.css .q-tag), а текстът на въпроса остава чист.
"""
import re

TAG_RE = re.compile(r'^\s*\[(INT/INL|INL|INT)\]\s*')


def split_tag(text):
    """(етикет или None, текстът без етикета)."""
    m = TAG_RE.match(text or '')
    if not m:
        return None, text
    return m.group(1), text[m.end():]


def with_tags(questions):
    """Копие на въпросите, в което водещият етикет е преместен от `question` в `tag`. Въпрос без етикет остава без `tag`."""
    out = []
    for q in questions:
        tag, rest = split_tag(q.get('question'))
        out.append({**q, 'question': rest, 'tag': tag} if tag else q)
    return out
