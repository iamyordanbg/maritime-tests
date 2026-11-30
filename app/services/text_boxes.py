"""Текстови кутийки (формули, схеми с текст), плаващи над клетките на листа — в .xls и .xlsx.

Такава кутийка не е клетка: xlrd/openpyxl не я виждат, затова текстът ѝ се четеше като „липсващ отговор“.
Тук текстът се чете директно от файла и се връща като [(ред_1_базиран, колона_0_базирана, текст)] —
същият вид като снимките, за да се свързва с въпросите/отговорите по същия начин (attach_text_boxes).

  * .xls: фигура с ClientAnchor, следвана от ClientTextbox (0xF00D); текстът е в записа TXO (0x01B6) и CONTINUE след него;
  * .xlsx: xdr:sp с xdr:txBody в drawing файла на листа (също вътре в mc:AlternateContent).
"""
import re
import struct
import unicodedata
import zipfile
from collections import defaultdict
from xml.etree import ElementTree as ET

from app.services.xls_images import (BIFF_BOF, BIFF_CONTINUE, BIFF_DRAWING, ESCHER_CLIENT_ANCHOR,
                                     _escher_walk, _is_drawing_record, _merged, _record_data, _records)
from app.services.xlsx_pictures import _NS, _sheet_drawing

BIFF_TXO = 0x01B6
ESCHER_CLIENT_TEXTBOX = 0xF00D     # маркер: към фигурата има текст (записът TXO след нея)
_MC = '{http://schemas.openxmlformats.org/markup-compatibility/2006}'
_A = '{%s}' % _NS['a']
_M_T = '{http://schemas.openxmlformats.org/officeDocument/2006/math}t'

# Шрифт Symbol пази гръцките букви и знаците в частния участък U+F0xx (байт 0x71 -> U+F071 = θ)
_SYMBOL_UPPER = 'ΑΒΧΔΕΦΓΗΙϑΚΛΜΝΟΠΘΡΣΤΥςΩΞΨΖ'
_SYMBOL_LOWER = 'αβχδεφγηιϕκλμνοπθρστυϖωξψζ'
_SYMBOL = {0x41 + i: c for i, c in enumerate(_SYMBOL_UPPER)}
_SYMBOL.update({0x61 + i: c for i, c in enumerate(_SYMBOL_LOWER)})
_SYMBOL.update({0xB1: '±', 0xB4: '×', 0xB8: '÷', 0xA3: '≤', 0xB3: '≥', 0xB9: '≠', 0xB0: '°', 0xD6: '√',
                0xA5: '∞', 0xAE: '→', 0xAC: '←', 0xB7: '•', 0xD7: '⋅', 0xB5: '∝', 0xBB: '≈', 0xBA: '≡',
                0x2D: '−', 0x44: 'Δ', 0xD1: '∇', 0xB6: '∂', 0xF2: '∫', 0xE5: '∑', 0xD5: '∏'})


def clean_text(text):
    """Гръцки букви от Symbol шрифта -> Unicode; „математическите“ букви (U+1D400..) -> обикновени.
    Останалите знаци не се пипат; празни редове и излишни интервали се свиват."""
    out = []
    for ch in text:
        cp = ord(ch)
        if 0xF020 <= cp <= 0xF0FF and (cp - 0xF000) in _SYMBOL:
            out.append(_SYMBOL[cp - 0xF000])
        elif 0x1D400 <= cp <= 0x1D7FF:
            out.append(unicodedata.normalize('NFKC', ch))
        elif ch in '\r\x0b\x07':
            out.append('\n')
        elif ch == '\x00':
            continue
        else:
            out.append(ch)
    return re.sub(r'\s+', ' ', ''.join(out)).strip()


def _txo_text(stream, recs, k):
    """Текстът на TXO запис k: cch знака в следващите CONTINUE (всеки започва с байт 0 = latin1 / 1 = utf-16le)."""
    cch = struct.unpack_from('<H', _record_data(stream, recs[k]), 10)[0]
    parts, got, j = [], 0, k + 1
    while got < cch and j < len(recs) and recs[j][0] == BIFF_CONTINUE:
        c = _record_data(stream, recs[j])
        if c:
            take = min(cch - got, (len(c) - 1) // (2 if c[0] else 1))
            parts.append(c[1:1 + take * 2].decode('utf-16le', 'replace') if c[0] else c[1:1 + take].decode('latin1'))
            got += take
        j += 1
    return ''.join(parts)


def _xls_anchor_cell(d, shapes):
    """(ред_0, колона_0) на горния ляв ъгъл на фигурата; ако ъгълът е в края на клетката — следващата клетка."""
    a = next((struct.unpack_from('<8H', d, b + 2) for t, _i, b, ln in shapes if t == ESCHER_CLIENT_ANCHOR and ln >= 18), None)
    if not a:
        return None
    col, dx, row, dy = a[0], a[1], a[2], a[3]
    return row + (1 if dy >= 224 else 0), col + (1 if dx >= 896 else 0)     # dy от 256, dx от 1024


def xls_text_boxes(filepath, sheet_index=0):
    """[(ред 1-базиран, колона 0-базирана, текст)] на непразните текстови кутийки на листа. При грешка None."""
    try:
        import sys
        from xlrd import compdoc
        with open(filepath, 'rb') as f:
            doc = compdoc.CompDoc(f.read(), sys.stdout, 0)
        stream = doc.get_named_stream('Workbook') or doc.get_named_stream('Book')
        if not stream:
            return None
        recs = list(_records(stream))
        found, pending, bof, last_cell = [], [], 0, None
        for k, (rtype, _o, _l) in enumerate(recs):
            if rtype == BIFF_BOF:
                bof += 1
            elif bof != sheet_index + 2:
                continue
            elif _is_drawing_record(recs, k):
                d = _merged(stream, recs, k) if rtype == BIFF_DRAWING else _record_data(stream, recs[k])
                shapes = _escher_walk(d, 0, len(d), [])
                cell = _xls_anchor_cell(d, shapes)
                if cell:
                    last_cell = cell
                if any(t == ESCHER_CLIENT_TEXTBOX for t, _i, _b, _ln in shapes) and last_cell:
                    pending.append(last_cell)         # ClientTextbox: тук следва текст (TXO) на последната фигура
            elif rtype == BIFF_TXO and pending:
                cell = pending.pop(0)
                text = clean_text(_txo_text(stream, recs, k))
                if text:
                    found.append((cell[0] + 1, cell[1], text))
        print(f"TEXT-BOXES: {len(found)} read from xls")
        return found
    except Exception as e:
        print(f"TEXT-BOXES: cannot read xls: {e}")
        return None


def _paragraph_text(p):
    return ''.join(e.text or '' for e in p.iter() if e.tag in (_A + 't', _M_T))


def xlsx_text_boxes(filepath, sheet_name=None):
    """[(ред 1-базиран, колона 0-базирана, текст)] на непразните текстови кутийки на листа. При грешка None."""
    try:
        with zipfile.ZipFile(filepath) as zf:
            drawing, _media = _sheet_drawing(zf, sheet_name)
            if not drawing:
                return []
            found = []
            for anchor in ET.fromstring(zf.read(drawing)):
                frm = anchor.find('xdr:from', _NS)
                if frm is None:                                  # absoluteAnchor: клетката е неизвестна -> ред 0
                    row, col = -1, -1
                else:
                    row, col = int(frm.find('xdr:row', _NS).text), int(frm.find('xdr:col', _NS).text)
                for fallback in list(anchor.iter(_MC + 'AlternateContent')):   # Choice и Fallback са едно и също
                    for fb in fallback.findall(_MC + 'Fallback'):
                        fallback.remove(fb)
                for sp in anchor.iter('{%s}sp' % _NS['xdr']):
                    body = sp.find('xdr:txBody', _NS)
                    if body is None:
                        continue
                    text = clean_text(' '.join(_paragraph_text(p) for p in body.iter(_A + 'p')))
                    if text:
                        found.append((row + 1, col, text))
            print(f"TEXT-BOXES: {len(found)} read from xlsx")
            return found
    except Exception as e:
        print(f"TEXT-BOXES: cannot read xlsx: {e}")
        return None


def text_box_cells(boxes, answer_cols):
    """{(ред, индекс_на_отговор)} — клетки на отговори, които са празни, но имат кутийка (за да се създаде отговор)."""
    return {(row, answer_cols.index(col)) for row, col, _t in boxes or () if col in answer_cols}


def attach_text_boxes(questions, q_rows, boxes, answer_cols=(), option_key='_ai', skip_rows=()):
    """Добавя текста на кутийките към отговорите/въпросите. Връща {'question': n, 'answer': m} (брой прикачени).

    Кутийка над колона на отговор, на който въпрос има такъв отговор -> към текста на ОТГОВОРА; всяка друга -> към текста
    на най-близкия предхождащ въпрос. Нищо не се измисля: кутийка без въпрос преди нея (или на пропуснат въпрос) не се брои."""
    import bisect
    by_q = defaultdict(list)
    for row, col, text in sorted(boxes or (), key=lambda b: (b[0], b[1])):
        if row in skip_rows:
            continue
        idx = bisect.bisect_right(q_rows, row) - 1
        if idx >= 0:
            by_q[idx].append((col, text))
    stats = {'question': 0, 'answer': 0}
    for idx, items in by_q.items():
        q = questions[idx]
        for col, text in items:
            opt = None
            if col in answer_cols:
                opt = next((o for o in q['options'] if o.get(option_key) == answer_cols.index(col)), None)
            if opt is not None:
                opt['text'] = f"{opt['text']} {text}".strip()
                stats['answer'] += 1
            else:
                q['question'] = f"{q['question']} {text}".strip()
                stats['question'] += 1
    return stats
