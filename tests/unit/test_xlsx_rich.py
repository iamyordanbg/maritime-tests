"""Верен отговор = оцветена част от текста на клетката (всеки нюанс); сивото/черното не отбелязва; файл със семейство 34 се отваря."""
import os
import re
import tempfile
import zipfile

import openpyxl
import pytest
from openpyxl.styles import Font

from app.routes.admin_tests_mgmt import parse_xls_colors
from app.services.sheet_import import sheet_names
from app.services.xlsx_rich import is_chromatic_rgb, open_workbook, rich_marked_cells


def test_every_shade_of_a_colour_counts_but_black_and_greys_do_not():
    for rgb in ('FF0000FF', '000000FF', 'FF1903BD', 'FF00B0F0', 'FF87CEEB', 'FFFF0000', 'FF00B050', '0000FF'):
        assert is_chromatic_rgb(rgb), rgb
    for rgb in ('FF000000', '00000000', 'FF374151', 'FF1F1F1F', 'FF808080', 'FFFFFFFF', '', None, 'zz', 'FF12'):
        assert not is_chromatic_rgb(rgb), rgb


def _rich(text, color=None, family=1):
    c = f'<color {color}/>' if color else ''
    return f'<r><rPr><sz val="11"/>{c}<rFont val="Calibri"/><family val="{family}"/></rPr><t>{text}</t></r>'


def _book(runs, cell_fonts=None, shared=True):
    """Лист: заглавие + 3 въпроса с 4 отговора. runs: {текст на отговор: (<color …> или None, семейство)} — клетката става с форматиран текст.
    shared=True: низовете са в общия списък (както ги записва Excel); False: вградени в клетката (inlineStr)."""
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['QUESTION', 'ANSWER a)', 'ANSWER b)', 'ANSWER c)', 'ANSWER d)'])
    for n in (1, 2, 3):
        ws.append([f'Question {n}'] + [f'q{n}a{k}' for k in 'abcd'])
    for coord, color in (cell_fonts or {}).items():
        ws[coord].font = Font(color=color)
    fd, path = tempfile.mkstemp(suffix='.xlsx'); os.close(fd); wb.save(path)
    fd, out = tempfile.mkstemp(suffix='.xlsx'); os.close(fd)
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(out, 'w') as dst:
        strings = []
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == 'xl/worksheets/sheet1.xml':
                text = data.decode('utf-8')
                for answer, (color, family) in runs.items():
                    plain = f'<is><t>{answer}</t></is>'
                    assert plain in text, answer
                    text = text.replace(plain, f'<is>{_rich(answer, color, family)}</is>')
                if shared:                                   # inlineStr -> общ списък (sharedStrings.xml)
                    def to_shared(m):
                        strings.append(m.group(2)); return f'<c r="{m.group(1)}" t="s"><v>{len(strings) - 1}</v></c>'
                    text = re.sub(r'<c r="([A-Z]+\d+)" t="inlineStr"><is>(.*?)</is></c>', to_shared, text)
                data = text.encode('utf-8')
            elif item.filename == '[Content_Types].xml' and shared:
                data = data.replace(b'</Types>', b'<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/></Types>')
            elif item.filename == 'xl/_rels/workbook.xml.rels' and shared:
                data = data.replace(b'</Relationships>', b'<Relationship Id="rIdSS" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/></Relationships>')
            dst.writestr(item, data)
        if shared:
            body = ''.join(f'<si>{x if x.startswith("<r>") else x}</si>' for x in strings)
            dst.writestr('xl/sharedStrings.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' + body + '</sst>')
    os.remove(path)
    return out


def _correct(qs):
    return [[o['letter'] for o in q['options'] if o['isCorrect']] for q in qs]


@pytest.mark.parametrize('shared', [True, False])
def test_coloured_part_of_the_text_marks_the_answer_in_any_shade(shared):
    path = _book({'q1ab': ('rgb="FF1903BD"', 1), 'q2ac': ('rgb="FF00B0F0"', 1), 'q3ad': ('rgb="FF0000FF"', 1)}, shared=shared)
    try:
        assert rich_marked_cells(path, 'Sheet') == {(2, 2), (3, 3), (4, 4)}
        qs = parse_xls_colors(path)
        assert _correct(qs) == [['b'], ['c'], ['d']] and qs.no_correct == []
    finally:
        os.remove(path)


@pytest.mark.parametrize('shared', [True, False])
def test_black_grey_and_default_runs_do_not_mark_anything(shared):
    path = _book({'q1aa': ('rgb="FF000000"', 1), 'q1ab': ('rgb="FF374151"', 1), 'q1ac': ('theme="1"', 1), 'q1ad': (None, 1)}, shared=shared)
    try:
        assert rich_marked_cells(path, 'Sheet') == set()
        qs = parse_xls_colors(path)
        assert _correct(qs)[0] == [] and [x['id'] for x in qs.no_correct] == [1, 2, 3]
    finally:
        os.remove(path)


def test_grey_cell_font_is_not_a_marking_but_a_coloured_one_still_is():
    path = _book({}, {'B2': 'FF1F1F1F', 'C2': 'FF374151', 'D3': 'FF0000FF', 'E4': 'FF1903BD'})
    try:
        assert _correct(parse_xls_colors(path)) == [[], ['c'], ['d']]
    finally:
        os.remove(path)


def test_font_family_above_14_opens_and_keeps_text_and_colours():
    path = _book({'q1ab': ('rgb="FF0000FF"', 34), 'q2aa': (None, 34)})
    try:
        try:
            openpyxl.load_workbook(path)
            raise AssertionError('openpyxl should not open this file')
        except ValueError as e:
            assert 'Max value is' in str(e)
        assert open_workbook(path).active['C2'].value == 'q1ab'
        assert sheet_names(path) == ['Sheet']
        qs = parse_xls_colors(path)
        assert len(qs) == 3 and _correct(qs)[0] == ['b'] and qs[1]['options'][0]['text'] == 'q2aa'
    finally:
        os.remove(path)


def test_ordinary_file_is_opened_by_openpyxl_unchanged(tmp_path):
    p = tmp_path / 'ok.xlsx'
    wb = openpyxl.Workbook(); wb.active['A1'] = 'x'; wb.save(p)
    assert open_workbook(str(p)).active['A1'].value == 'x'
