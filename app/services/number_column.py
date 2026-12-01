"""Колона с номера на въпросите (само Excel; PDF има свой четец).

Някои файлове нямат заглавен ред, а колона A съдържа само номера („46.“, „52“), въпросът е в B, отговорите — от C нататък.
Старото правило (въпрос в колона A) прави номера „въпрос“, а текста на въпроса — отговор a).
Редовете без номер в A (напр. „Signal flag … means“ със снимка) са пълноценни въпроси — четат се по колоната на въпроса.

Разпознава се само когато са изпълнени ВСИЧКИ условия:
  1. всяка непразна клетка в колона A (без първия ред, ако той е думи — заглавие) е число („52“, „52.“, „52)“) — най-малко 3;
  2. поне 80% от номерираните редове имат текст в колона B и той не е просто число;
  3. има най-малко още две колони (отговори) след B.
Иначе — старото поведение (въпрос в колона A) не се променя."""
import re

_NUMBER = re.compile(r'^\d{1,4}\s*[.)]?$')
MIN_NUMBERED = 3
MIN_WITH_TEXT = 0.8


def is_number(value):
    """Число като номер на въпрос: 52, 52.0, '52', '52.', '52)'."""
    if value is None or isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return float(value).is_integer() and value >= 0
    return bool(_NUMBER.match(str(value).strip()))


def _filled(value):
    return value is not None and str(value).strip() != ''


def numbered_layout(rows, ncols, default_first):
    """(първи ред 0-базиран, колона на въпроса, [колони на отговорите]) или None.

    rows — стойностите на ВСИЧКИ редове на листа; ncols — брой колони; default_first — първият ред по старото правило.
    Ред 1 е данни (а не заглавие), когато номерът е вече в него; иначе остава default_first."""
    if ncols < 4 or not rows:
        return None
    numbered = []
    for i, row in enumerate(rows):
        value = row[0] if len(row) > 0 else None
        if not _filled(value):
            continue
        if not is_number(value):
            if i == 0:
                continue                                    # думи в първия ред = заглавие
            return None                                     # текст в A на ред с данни = старият формат
        numbered.append(i)
    if len(numbered) < MIN_NUMBERED:
        return None
    with_text = sum(1 for i in numbered if len(rows[i]) > 1 and _filled(rows[i][1]) and not is_number(rows[i][1]))
    if with_text < MIN_WITH_TEXT * len(numbered):
        return None
    first = 0 if numbered[0] == 0 else default_first
    return first, 1, list(range(2, ncols))
