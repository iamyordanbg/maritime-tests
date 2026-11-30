import openpyxl

from app.services.sheet_import import free_title, scan_sheets, sheet_names, sheet_title, totals


def test_titles():
    assert sheet_title('Book', ' A ', False) == 'Book'
    assert sheet_title('Book', ' A ', True) == 'Book - A'
    assert free_title('T', lambda t: False) == 'T'
    assert free_title('T', lambda t: t in ('T', 'T (1)')) == 'T (2)'


def test_names_and_scan_survive_a_broken_sheet(tmp_path):
    wb = openpyxl.Workbook(); wb.active.title = 'A'; wb.create_sheet('B')
    p = str(tmp_path / 'x.xlsx'); wb.save(p)
    assert sheet_names(p) == ['A', 'B']

    def parse(path, i):
        if i == 1:
            raise ValueError('boom')
        return [1, 2]
    rows = scan_sheets(p, parse, lambda q: {'questions': len(q), 'pictures_total': 3})
    assert rows[0]['questions'] == 2 and rows[1]['error'] == 'boom' and rows[1]['questions'] == 0
    assert totals(rows)['questions'] == 2 and totals(rows)['pictures_total'] == 3
