"""Етикет на режима пред въпроса (INL / INT / INT/INL) за администрациите, които го ползват (services/administration.py).

Откъде идва: при качване на тест за такава администрация импортерът взема колоната „Category“ на файла (BOTH INTERNATIONAL & INLAND /
INLAND ONLY / INTERNATIONAL ONLY) и я записва като поле `tag` на въпроса (`apply_category_tags`). Етикет в началото на текста
("[INL] Which light(s) ...") също се разпознава и се отделя в `tag` при показване (`with_tags`). Интерфейсът рисува `tag` като малка
значка (css/reading-theme.css .q-tag), а текстът на въпроса остава чист.
"""
import re

TAG_RE = re.compile(r'^\s*\[(INT/INL|INL|INT)\]\s*')


def split_tag(text):
    """(етикет или None, текстът без етикета)."""
    m = TAG_RE.match(text or '')
    if not m:
        return None, text
    return m.group(1), text[m.end():]


def tag_from_category(text):
    """INT/INL, INL или INT по текста на категорията от файла; None, ако категорията е празна или непозната."""
    words = (text or '').upper()
    inland, international = 'INLAND' in words, 'INTERNATIONAL' in words
    if inland and international:
        return 'INT/INL'
    if inland:
        return 'INL'
    if international:
        return 'INT'
    return None


def apply_category_tags(questions, administration):
    """Въпросите за записване: колоната „Category“ на файла става `tag` (само за администрация с етикети), иначе се изхвърля."""
    from app.services.administration import shows_category_tags
    keep = shows_category_tags(administration)
    out = []
    for q in questions:
        q = dict(q)
        tag = tag_from_category(q.pop('category', None)) if keep else None
        q.pop('category', None)
        if tag:
            q['tag'] = tag
        out.append(q)
    return out


def with_tags(questions):
    """Копие на въпросите, в което водещият етикет е преместен от `question` в `tag`. Въпрос без етикет остава без `tag`."""
    out = []
    for q in questions:
        if q.get('tag'):
            out.append(q)
            continue
        tag, rest = split_tag(q.get('question'))
        out.append({**q, 'question': rest, 'tag': tag} if tag else q)
    return out
