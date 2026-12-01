"""Двуредови въпроси в Excel: въпросът е разделен на два реда (напр. „Сигналният флаг“ + „означава“), а отговорите са
слети вертикално. Вторият ред е ПРОДЪЛЖЕНИЕ на първия, не отделен въпрос.

Сигнали (само за Excel; PDF има свой четец):
  1. слята вертикално клетка в колона на отговор, която покрива реда и реда над него;
  2. резервно: ред без никакви отговори, между него и горния няма линия на рамката в колоната на въпроса, а таблицата има рамка.
Ако няма нито едно от двете — един ред е един въпрос, както досега.
"""
from collections import defaultdict


def find_continuations(first, last, has_question, has_answer, merged_top, line_between, framed):
    """{ред на продължение: ред на въпроса} за редове first..last (1-базирани).

    has_question(r), has_answer(r) — има ли текст на въпрос / отговор (текст, снимка или кутийка) на реда;
    merged_top(r) — най-горният ред на вертикално слята клетка отговор, покриваща r и реда над него (None = няма);
    line_between(r) — има ли линия на рамката между r-1 и r в колоната на въпроса; framed(r) — таблицата е с рамка при r."""
    continued, base = {}, None
    for r in range(first, last + 1):
        if not has_question(r):
            base = None
            continue
        if base is not None:
            top = merged_top(r)
            if (top is not None and top >= base) or (framed(r) and not has_answer(r) and not line_between(r)):
                continued[r] = base
                continue
        base = r
    return continued


class RowBlocks:
    """Какво е продължение на какво + помощници за прилагане върху снимки, кутийки и клетки."""

    def __init__(self, continued=None):
        self.continued = dict(continued or {})
        self.followers = defaultdict(list)
        for row, base in sorted(self.continued.items()):
            self.followers[base].append(row)

    def __bool__(self):
        return bool(self.continued)

    def base_of(self, row):
        return self.continued.get(row, row)

    def rows_of(self, base):
        """Редът на въпроса + редовете на продължението му (по ред)."""
        return [base] + self.followers.get(base, [])

    def remap(self, items):
        """Снимки/кутийки (ред, ...) — редът на продължението става ред на въпроса (така се свързват с НЕГО)."""
        return [(self.base_of(it[0]),) + tuple(it[1:]) for it in items] if self else list(items)


def join_text(parts):
    """Текстовете на редовете, залепени с един интервал (празните се пропускат)."""
    return ' '.join(str(p).strip() for p in parts if p is not None and str(p).strip())


def _sides(border):
    return [getattr(border, s, None) for s in ('left', 'right', 'top', 'bottom')]


def xlsx_blocks(ws, qcol, acols, first, content_cells):
    """RowBlocks за openpyxl лист. qcol/acols — 0-базирани колони; content_cells — {(ред, колона)} със снимка/кутийка."""
    cover = {}
    for rng in ws.merged_cells.ranges:
        for c in range(rng.min_col, rng.max_col + 1):
            if c - 1 in acols:
                for r in range(rng.min_row + 1, rng.max_row + 1):
                    cover[(r, c - 1)] = rng.min_row

    def qcell(r):
        return ws.cell(r, qcol + 1)

    def has_answer(r):
        return any(str(ws.cell(r, c + 1).value or '').strip() or (r, c) in content_cells for c in acols)

    def line_between(r):
        return bool(qcell(r - 1).border.bottom.style or qcell(r).border.top.style)

    def framed(r):
        return any(getattr(s, 'style', None) for s in _sides(qcell(r - 1).border))

    return RowBlocks(find_continuations(
        first, ws.max_row, lambda r: bool(str(qcell(r).value or '').strip()), has_answer,
        lambda r: max((cover[(r, c)] for c in acols if (r, c) in cover), default=None), line_between, framed))


def xls_blocks(wb, ws, qcol, acols, first, content_cells):
    """RowBlocks за xlrd лист (formatting_info=True). first — 0-базиран първи ред на въпросите; редовете в резултата са 1-базирани."""
    cover = {}
    for rlo, rhi, clo, chi in ws.merged_cells:
        for c in range(clo, chi):
            if c in acols:
                for r0 in range(rlo + 1, rhi):
                    cover[(r0 + 1, c)] = rlo + 1

    def border(r, c):
        return wb.xf_list[ws.cell_xf_index(r - 1, c)].border

    def has_answer(r):
        return any(str(ws.cell(r - 1, c).value or '').strip() or (r, c) in content_cells for c in acols if c < ws.ncols)

    def line_between(r):
        return bool(border(r - 1, qcol).bottom_line_style or border(r, qcol).top_line_style)

    def framed(r):
        b = border(r - 1, qcol)
        return bool(b.left_line_style or b.right_line_style or b.top_line_style or b.bottom_line_style)

    return RowBlocks(find_continuations(
        first + 1, ws.nrows, lambda r: bool(str(ws.cell(r - 1, qcol).value or '').strip()), has_answer,
        lambda r: max((cover[(r, c)] for c in acols if (r, c) in cover), default=None), line_between, framed))


def question_rows(first, last, has_question, blocks):
    """Редовете на въпросите (без продълженията) от first до last, по ред."""
    return [r for r in range(first, last + 1) if r not in blocks.continued and has_question(r)]
