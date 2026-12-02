"""Векторен EMF (многоъгълници, линии, правоъгълници, елипси) -> PNG, без външни програми.

Excel/Word пази част от схемите (напр. етикети за опасност) като Windows метафайл от чисти фигури. Тук се рисуват записите,
които тези схеми реално ползват. ВАЖНО: ако метафайлът съдържа нещо, което не умеем да рисуваме точно (текст, щриховки,
EMF+ без обикновен вариант, непознат запис), се връща None — извикващият го отчита като НЕПРОЧЕТЕНА снимка и админът получава
предупреждение. Никога не се връща приблизителна/непълна картинка като вярна.
"""
import io
import struct

HEADER, EOF, POLYGON, POLYLINE = 1, 14, 3, 4
SETWINDOWEXTEX, SETWINDOWORGEX = 9, 10
SETBKMODE, SETPOLYFILLMODE, SETTEXTALIGN, SETTEXTCOLOR, SETICMMODE = 18, 19, 22, 24, 98
SAVEDC, RESTOREDC, SETWORLDTRANSFORM, MODIFYWORLDTRANSFORM = 33, 34, 35, 36
SELECTOBJECT, CREATEBRUSHINDIRECT, DELETEOBJECT, ELLIPSE, RECTANGLE = 37, 39, 40, 42, 43
GDICOMMENT, BITBLT, EXTCREATEFONT, EXTTEXTOUTW, POLYGON16, POLYLINE16, EXTCREATEPEN = 70, 76, 82, 84, 86, 87, 95
_IGNORED = {SETBKMODE, SETTEXTALIGN, SETTEXTCOLOR, SETICMMODE, EXTCREATEFONT, SETWINDOWEXTEX}
_DST_NOOP_ROP = 0xAA0029            # BitBlt „остави мястото както е“
_SUPERSAMPLE, _OUT_SCALE, _MAX_SIDE = 4, 2, 4000


class Unsupported(Exception):
    """Метафайлът има запис, който не умеем да рисуваме точно."""


def _color(ref):
    return (ref & 255, (ref >> 8) & 255, (ref >> 16) & 255)


class _State:
    def __init__(self):
        self.m = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)          # eM11 eM12 eM21 eM22 eDx eDy
        self.org = (0, 0)
        self.brush, self.pen, self.fill_mode = ('stock', 0), ('stock', 8), 1

    def copy(self):
        s = _State()
        s.m, s.org, s.brush, s.pen, s.fill_mode = self.m, self.org, self.brush, self.pen, self.fill_mode
        return s

    def apply(self, x, y):
        a, b, c, d, e, f = self.m
        return x * a + y * c + e - self.org[0], x * b + y * d + f - self.org[1]


def _mul(x, m):
    """Матрица x, после m (ред-вектор като в GDI): p·x·m."""
    return (x[0] * m[0] + x[1] * m[2], x[0] * m[1] + x[1] * m[3], x[2] * m[0] + x[3] * m[2], x[2] * m[1] + x[3] * m[3],
            x[4] * m[0] + x[5] * m[2] + m[4], x[4] * m[1] + x[5] * m[3] + m[5])


def _check_comment(data):
    """EMF+ записите се пропускат САМО когато са „двойни“ (обикновените записи казват същото). Иначе картинката е само в EMF+.
    data = съдържанието на коментара без дължината: 'EMF+', после EMF+ записи (тип 2, флагове 2, ...); първият е хедърът 0x4001."""
    if data[:4] == b'EMF+' and len(data) >= 8 and struct.unpack_from('<H', data, 4)[0] == 0x4001:
        if not struct.unpack_from('<H', data, 6)[0] & 1:
            raise Unsupported('EMF+ only')


def _points16(body, count_at):
    n, = struct.unpack_from('<I', body, count_at)
    return [struct.unpack_from('<hh', body, count_at + 4 + 4 * i) for i in range(n)]


def _points32(body, count_at):
    n, = struct.unpack_from('<I', body, count_at)
    return [struct.unpack_from('<ii', body, count_at + 4 + 8 * i) for i in range(n)]


def _brush_colour(st, objects):
    """Цвят на запълването или None (без запълване)."""
    kind, val = st.brush
    if kind == 'stock':
        return {0: (255, 255, 255), 4: (0, 0, 0), 5: None}[val]
    return objects[val][1]


def render_emf(data):
    """(png_bytes, 'png') или None, когато метафайлът не може да се нарисува точно."""
    try:
        return _render(data)
    except (Unsupported, struct.error, IndexError, KeyError, ValueError, OverflowError, MemoryError):
        return None


def _render(data):
    from PIL import Image, ImageDraw
    left, top, right, bottom = struct.unpack_from('<4i', data, 8)
    width, height = right - left + 1, bottom - top + 1
    if not (0 < width <= _MAX_SIDE and 0 < height <= _MAX_SIDE):
        raise Unsupported('size')
    k = _SUPERSAMPLE
    img = Image.new('RGB', (width * k, height * k), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    objects, st, stack, drawn = {}, _State(), [], 0
    pos = 0
    while pos + 8 <= len(data):
        rtype, size = struct.unpack_from('<II', data, pos)
        if size < 8 or pos + size > len(data):
            raise Unsupported('broken record')
        body = data[pos + 8:pos + size]
        pos += size
        if rtype in (HEADER, EOF) or rtype in _IGNORED:
            if rtype == EOF:
                break
        elif rtype == SETWINDOWORGEX:
            st.org = struct.unpack_from('<ii', body)
        elif rtype == SAVEDC:
            stack.append(st.copy())
        elif rtype == RESTOREDC:
            n, = struct.unpack_from('<i', body)
            if n >= 0 or len(stack) < -n:
                raise Unsupported('restoredc')
            for _ in range(-n):
                st = stack.pop()
        elif rtype == SETWORLDTRANSFORM:
            st.m = struct.unpack_from('<6f', body)
        elif rtype == MODIFYWORLDTRANSFORM:
            x, mode = struct.unpack_from('<6fI', body)[:6], struct.unpack_from('<I', body, 24)[0]
            st.m = {1: (1.0, 0.0, 0.0, 1.0, 0.0, 0.0), 2: _mul(x, st.m), 3: _mul(st.m, x), 4: x}[mode]
        elif rtype == SETPOLYFILLMODE:
            st.fill_mode, = struct.unpack_from('<I', body)
        elif rtype == CREATEBRUSHINDIRECT:
            ih, style, color, _hatch = struct.unpack_from('<IIII', body)
            if style == 1:
                objects[ih] = ('brush', None)
            elif style == 0:
                objects[ih] = ('brush', _color(color))
            else:
                raise Unsupported('hatch brush')
        elif rtype == EXTCREATEPEN:
            ih, = struct.unpack_from('<I', body)
            style, pen_width, brush_style, color = struct.unpack_from('<IIII', body, 20)
            if brush_style != 0:
                raise Unsupported('pen brush')
            objects[ih] = ('pen', _color(color), pen_width, style & 0xF)
        elif rtype == SELECTOBJECT:
            ih, = struct.unpack_from('<I', body)
            if ih & 0x80000000:
                stock = ih & 0x7FFFFFFF
                if stock in (0, 4, 5):
                    st.brush = ('stock', stock)
                elif stock in (6, 7, 8):
                    st.pen = ('stock', stock)
                elif stock not in range(10, 18):             # шрифтове/палитра — не влияят на фигурите
                    raise Unsupported('stock object')
            elif objects.get(ih, ('',))[0] == 'pen':
                st.pen = ('obj', ih)
            elif ih in objects:
                st.brush = ('obj', ih)
            # шрифт (ih от EXTCREATEFONT) — не рисуваме текст, виж EXTTEXTOUTW
        elif rtype == DELETEOBJECT:
            continue
        elif rtype == GDICOMMENT:
            _check_comment(body[4:])
        elif rtype == BITBLT:
            if struct.unpack_from('<I', body, 32)[0] != _DST_NOOP_ROP:
                raise Unsupported('bitblt')
        elif rtype == EXTTEXTOUTW:
            n, = struct.unpack_from('<I', body, 36)
            off, = struct.unpack_from('<I', body, 40)
            if data[pos - size + off:pos - size + off + 2 * n].decode('utf-16-le').strip():
                raise Unsupported('text')
        elif rtype in (POLYGON16, POLYGON, POLYLINE16, POLYLINE, RECTANGLE, ELLIPSE):
            drawn += 1
            _draw(draw, st, rtype, body, objects, k, (left, top))
        else:
            raise Unsupported(f'record {rtype}')
    if not drawn:
        raise Unsupported('nothing drawn')
    out = img.resize((width * _OUT_SCALE, height * _OUT_SCALE), Image.LANCZOS)
    buf = io.BytesIO()
    out.save(buf, 'PNG')
    return buf.getvalue(), 'png'


def _draw(draw, st, rtype, body, objects, k, origin):
    def dev(points):
        return [((px - origin[0]) * k, (py - origin[1]) * k) for px, py in (st.apply(x, y) for x, y in points)]
    if rtype in (POLYGON16, POLYLINE16):
        pts = dev(_points16(body, 16))
    elif rtype in (POLYGON, POLYLINE):
        pts = dev(_points32(body, 16))
    else:
        l, t, r, b = struct.unpack_from('<4i', body)
        pts = dev([(l, t), (r, t), (r, b), (l, b)])
    if len(pts) < 2:
        raise Unsupported('too few points')
    closed = rtype in (POLYGON16, POLYGON, RECTANGLE, ELLIPSE)
    fill = _brush_colour(st, objects) if closed else None
    pen = None
    if st.pen != ('stock', 8):
        _kind, colour, width, style = objects[st.pen[1]] if st.pen[0] == 'obj' else ('pen', (0, 0, 0) if st.pen[1] == 7 else (255, 255, 255), 0, 0)
        if style not in (0, 5):                       # само плътна линия (PS_SOLID; 5 = NULL е по-горе като stock)
            raise Unsupported('pen style')
        pen = (colour, width, style) if style == 0 else None
    if rtype == ELLIPSE:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        box = (min(xs), min(ys), max(xs), max(ys))
        draw.ellipse(box, fill=fill, outline=pen[0] if pen else None, width=max(1, round(_pen_width(st, pen, k))) if pen else 1)
        return
    if fill is not None:
        if st.fill_mode not in (1, 2):
            raise Unsupported('fill mode')
        draw.polygon(pts, fill=fill)
    if pen:
        draw.line(pts + ([pts[0]] if closed else []), fill=pen[0], width=max(1, round(_pen_width(st, pen, k))), joint='curve')


def _pen_width(st, pen, k):
    scale = (abs(st.m[0] * st.m[3] - st.m[1] * st.m[2])) ** 0.5
    return (pen[1] or 1) * scale * k
