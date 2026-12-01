"""Къде реално се вижда една снимка в листа, и на кой въпрос е тя.

Excel пази за снимката само ъгъл на закачане (ред + отстъп) и ъгъл на края. Редът на закачане често не е мястото, където
снимката се вижда: отстъпът може да я бута надолу, а височините на редовете са различни. Тук позицията се смята във
вертикални пиксели (отстъп + височини на редовете) и снимката отива на въпроса, с чийто блок се застъпва най-много.
Блокът на въпроса е от реда му до реда на следващия въпрос (двуредовите въпроси и празните редове под въпроса — вътре).

extent на снимка = (горен_ред, отстъп_горе, долен_ред | None, отстъп_долу | височина, единица):
  редове са 1-базирани; единица 'px' (отстъпите са в пиксели) или 'frac' (дял от височината на реда, както в .xls).
  долен_ред None -> четвъртото число е височината на снимката в пиксели.
"""
import bisect

EMU_PER_PX = 9525
PT_TO_PX = 96 / 72


class Located(tuple):
    """Обикновен кортеж (ред, колона, ...), който носи и extent на снимката (None = неизвестен)."""
    extent = None


def located(items, extent):
    out = Located(items)
    out.extent = extent
    return out


class RowAxis:
    """Вертикалната ос на листа: горният ръб на всеки ред в пиксели."""

    def __init__(self, height_px):
        self.height = height_px         # height_px(ред 1-базиран) -> височина в пиксели
        self._tops = [0.0]              # _tops[i] = горен ръб на ред i+1

    def top(self, row):
        while len(self._tops) < row:
            self._tops.append(self._tops[-1] + self.height(len(self._tops)))
        return self._tops[row - 1]

    def clamped(self, row, offset, unit):
        """Отстъп в реда в пиксели; не повече от височината на реда (така Excel го показва)."""
        h = self.height(row)
        return min(max(offset * h if unit == 'frac' else offset, 0), h)

    def span(self, extent):
        """(горе, долу) на снимката в пиксели."""
        r0, o0, r1, o1, unit = extent
        top = self.top(r0) + self.clamped(r0, o0, unit)
        bottom = top + o1 if r1 is None else self.top(r1) + self.clamped(r1, o1, unit)
        return top, max(bottom, top + 1)


def place_pictures(pictures, question_rows, blocks, axis):
    """Снимките като (ред_на_въпроса, колона, ...). question_rows — редовете на въпросите (без продълженията, нарастващо);
    blocks — RowBlocks (двуредови въпроси); axis — RowAxis. Снимка без известна позиция или извън всички въпроси запазва реда си
    (само продължението на въпрос се връща на въпроса му). Снимка, която се вижда върху въпроса, на който е закачена, не променя реда
    си — така „снимка в колона на отговор на реда на въпроса = снимка на отговора“ и „всяка друга = на въпроса“ остават както са."""
    tops = [axis.top(r) for r in question_rows]
    out = []
    for pic in pictures:
        extent = getattr(pic, 'extent', None)
        row = blocks.base_of(pic[0])
        if extent and tops:
            top, bottom = axis.span(extent)
            first = max(bisect.bisect_right(tops, top) - 1, 0)
            last = max(bisect.bisect_right(tops, bottom) - 1, 0)
            best, best_overlap = None, 0
            for i in range(first, last + 1):
                end = tops[i + 1] if i + 1 < len(tops) else float('inf')
                overlap = min(bottom, end) - max(top, tops[i])
                if overlap > best_overlap:
                    best, best_overlap = i, overlap
            if best is not None and best != bisect.bisect_right(question_rows, row) - 1:
                row = question_rows[best]       # снимката се вижда върху друг въпрос, не върху този, на който е закачена
        out.append((row,) + tuple(pic[1:]))
    return out


def xlsx_axis(ws):
    """RowAxis на openpyxl лист: височини от файла, иначе стандартната; скрит ред = 0."""
    default = ws.sheet_format.defaultRowHeight or 15

    def height(row):
        dim = ws.row_dimensions.get(row)
        if dim is not None and dim.hidden:
            return 0
        return (dim.height if dim is not None and dim.height else default) * PT_TO_PX
    return RowAxis(height)
