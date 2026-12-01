"""Excel .xlsx: два случая, които openpyxl не обработва.

1. Цвят ВЪТРЕ в клетката. Когато само текстът (част от текста) е оцветен, а шрифтът на клетката е черен, openpyxl връща
   чист текст и цветът се губи — верният отговор не се разпознава. rich_marked_cells чете форматираните части
   директно от zip-а на файла и връща клетките, в които има част с цвят, различен от черния (всеки нюанс: тъмно и светло синьо,
   червено, зелено …).
2. Файл, който openpyxl не отваря („Max value is 14“): Excel допуска номер на шрифтово семейство над 14, openpyxl — не.
   open_workbook зарежда файла и при такава стойност (нечетимото поле се замества, текстът и цветовете остават).
"""
import os
import re
import tempfile
import zipfile
from xml.etree import ElementTree as ET

_NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
       'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
       'rel': 'http://schemas.openxmlformats.org/package/2006/relationships'}
_M = '{%s}' % _NS['m']
BLACK_THEMES = ('0', '1')                 # теми 0 и 1 = текст/фон по подразбиране (не са отбелязване)
BLACK_INDEXED = ('8', '64')               # индекс 8 = черно, 64 = цвят по подразбиране
MAX_FAMILY = 14
CHROMA_MIN = 40                           # разлика между най-силния и най-слабия канал; под нея цветът е сив/черен/бял
_FAMILY = re.compile(rb'(<family\s+val=")(\d+)(")')


def is_chromatic_rgb(rgb):
    """RGB низ (AARRGGBB или RRGGBB) -> True само за истински цвят (всеки нюанс на синьо, червено, зелено …).
    Черното и сивите (напр. 374151, 1F1F1F — тъмен текст, не отбелязване) не са цвят."""
    value = str(rgb or '').strip()[-6:]
    if len(value) != 6:
        return False
    try:
        r, g, b = (int(value[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return False
    return max(r, g, b) - min(r, g, b) >= CHROMA_MIN


def is_marked_color(color):
    """XML елемент <color …> -> True, ако е цвят, различен от черния/по подразбиране (всеки нюанс е „отбелязано“)."""
    if color is None:
        return False
    rgb, theme, indexed = color.get('rgb'), color.get('theme'), color.get('indexed')
    if rgb is not None:
        return is_chromatic_rgb(rgb)
    if theme is not None:
        return theme not in BLACK_THEMES
    if indexed is not None:
        return indexed not in BLACK_INDEXED
    return False                          # <color auto="1"/> и без цвят — не е отбелязано


def _run_is_marked(run):
    props = run.find(_M + 'rPr')
    text = ''.join(t.text or '' for t in run.iter(_M + 't'))
    return bool(text.strip()) and props is not None and is_marked_color(props.find(_M + 'color'))


def _item_is_marked(si):
    """Низ с форматирани части (<r>), в който поне една част с текст е оцветена."""
    return any(_run_is_marked(r) for r in si.findall(_M + 'r'))


def _sheet_path(zf, sheet_title):
    wb = ET.fromstring(zf.read('xl/workbook.xml'))
    rid = next((s.get('{%s}id' % _NS['r']) for s in wb.iter(_M + 'sheet') if s.get('name') == sheet_title), None)
    if rid is None:
        return None
    rels = ET.fromstring(zf.read('xl/_rels/workbook.xml.rels'))
    target = next((r.get('Target') for r in rels if r.get('Id') == rid), None)
    if not target:
        return None
    return target.lstrip('/') if target.startswith('/') else 'xl/' + target


def _col_index(letters):
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def rich_marked_cells(filepath, sheet_title):
    """{(ред 1-базиран, колона 0-базирана)} на клетките с оцветена част от текста на листа. Грешка при четене -> празно множество."""
    try:
        with zipfile.ZipFile(filepath) as zf:
            path = _sheet_path(zf, sheet_title)
            if not path:
                return set()
            marked = set()
            if 'xl/sharedStrings.xml' in zf.namelist():
                strings = ET.fromstring(zf.read('xl/sharedStrings.xml'))
                marked = {i for i, si in enumerate(strings.findall(_M + 'si')) if _item_is_marked(si)}
            sheet = ET.fromstring(zf.read(path))
    except (KeyError, zipfile.BadZipFile, ET.ParseError, OSError):
        return set()
    out = set()
    for c in sheet.iter(_M + 'c'):
        kind = c.get('t')
        if kind == 's':                              # общ списък с низове (Excel)
            v = c.find(_M + 'v')
            hit = v is not None and bool(v.text) and int(v.text) in marked
        elif kind == 'inlineStr':                    # низ в самата клетка (други програми)
            inline = c.find(_M + 'is')
            hit = inline is not None and _item_is_marked(inline)
        else:
            continue
        m = re.match(r'([A-Z]+)(\d+)$', c.get('r') or '')
        if hit and m:
            out.add((int(m.group(2)), _col_index(m.group(1))))
    return out


def _repaired_copy(filepath):
    """Копие на файла, в което номерата на шрифтово семейство над 14 са сведени до допустимата стойност; връща път до временния файл."""
    fd, tmp = tempfile.mkstemp(suffix='.xlsx')
    os.close(fd)
    clamp = lambda m: m.group(1) + (m.group(2) if int(m.group(2)) <= MAX_FAMILY else b'2') + m.group(3)
    with zipfile.ZipFile(filepath) as src, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename in ('xl/sharedStrings.xml', 'xl/styles.xml') or item.filename.startswith('xl/worksheets/'):
                data = _FAMILY.sub(clamp, data)
            dst.writestr(item, data)
    return tmp


def open_workbook(filepath, **kwargs):
    """openpyxl.load_workbook, който отваря и файлове с шрифтово семейство над 14."""
    import openpyxl
    try:
        return openpyxl.load_workbook(filepath, **kwargs)
    except ValueError as e:
        if 'Max value is' not in str(e):
            raise
    tmp = _repaired_copy(filepath)
    try:
        kwargs.pop('read_only', None)          # заредено изцяло в паметта — временният файл може да се изтрие веднага
        return openpyxl.load_workbook(tmp, **kwargs)
    finally:
        os.remove(tmp)
