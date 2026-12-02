"""PDF, в който част от картинките не са цели снимки, а хиляди дребни парчета и чертежи (напр. етикети за опасност,
превърнати от векторна рисунка). Такъв файл се чете по ОТДЕЛЕН път — „графичен режим“:
  * режимът се включва САМО за файл с много дребни картинки (GRAPHIC_MODE_MIN) — обикновените PDF файлове не го ползват и се четат както преди;
  * в него всяка клетка, в която има нещо нарисувано, става ЕДНА снимка: мястото ѝ се изрязва от изрисуваната страница (мащаб CROP_SCALE).
    Къде има нарисувано се познава от същата страница, изрисувана БЕЗ текста (остават мрежата, снимките и чертежите).
    Позициите на картинните обекти в такъв файл не се ползват — част от тях са скрити или на друго място (виж page_pictures);
Парчета над ръба на страницата не се виждат и не са снимки. Нищо не се налучква: клетка, чието съдържание не може да се отдели сигурно
(плътно запълване, рисунка извън таблицата), се отчита като непрочетена снимка и админът получава предупреждение.
"""
import io

GRAPHIC_MODE_MIN = 50       # толкова дребни картинки (<TINY_PT) във файла включват графичния режим
TINY_PT = 3.0               # pt: картинка по-малка от това в една от страните е парче
DETECT_SCALE = 2.0          # мащаб на изрисуването без текст (само за откриване)
CROP_SCALE = 4.0            # мащаб на изрязаните снимки
CELL_MARGIN = 3.0           # pt: рамката на клетката (линиите на мрежата) не е съдържание
MIN_DARK_PIXELS = 25        # по-малко „нарисувани“ точки в клетката = празна клетка
WHITE = 245                 # точка е „нарисувана“, ако някой канал е по-тъмен от това
PAD_PX = 6                  # допълнително място около изрязаната картинка (в точки на CROP_SCALE)


def tiny_image_count(rpage, raw):
    """Колко дребни картинки (парчета) има в страницата."""
    total = 0
    for obj in rpage.get_objects(filter=[raw.FPDF_PAGEOBJ_IMAGE]):
        left, bottom, right, top = obj.get_bounds()
        if right - left < TINY_PT or top - bottom < TINY_PT:
            total += 1
    return total


def is_tiny(bounds):
    left, bottom, right, top = bounds
    return right - left < TINY_PT or top - bottom < TINY_PT


def _drawn_mask(image):
    import numpy as np
    return np.array(image.convert('RGB')).min(axis=2) < WHITE


def _is_plain_fill(region):
    """Плътно запълнена клетка (оцветен фон) не е картинка."""
    return region.size > 0 and region.mean() > 0.97


def graphic_cells(rpage_no_text, xs, ys):
    """{(ред, колона): (x0, y0, x1, y1)} в точки на страницата (от горния ляв ъгъл) — клетките, в които има нарисувано,
    с рамката на нарисуваното. Плътно запълнените клетки се връщат отделно като втори списък [(ред, колона)]."""
    import numpy as np
    mask = _drawn_mask(rpage_no_text.render(scale=DETECT_SCALE).to_pil())
    found, fills = {}, []
    for r in range(len(ys) - 1):
        for c in range(len(xs) - 1):
            x0, x1 = int((xs[c] + CELL_MARGIN) * DETECT_SCALE), int((xs[c + 1] - CELL_MARGIN) * DETECT_SCALE)
            y0, y1 = int((ys[r] + CELL_MARGIN) * DETECT_SCALE), int((ys[r + 1] - CELL_MARGIN) * DETECT_SCALE)
            region = mask[y0:y1, x0:x1]
            if region.size == 0 or region.sum() < MIN_DARK_PIXELS:
                continue
            if _is_plain_fill(region):
                fills.append((r, c))
                continue
            rows, cols = np.where(region)
            found[(r, c)] = ((x0 + cols.min()) / DETECT_SCALE, (y0 + rows.min()) / DETECT_SCALE,
                             (x0 + cols.max() + 1) / DETECT_SCALE, (y0 + rows.max() + 1) / DETECT_SCALE)
    return found, fills


def graphics_outside_table(rpage_no_text, xs, ys):
    """Колко точки са нарисувани извън таблицата (над/под/отляво/отдясно, без полето на страницата 0–10 pt) — картинка извън клетка."""
    import numpy as np
    mask = _drawn_mask(rpage_no_text.render(scale=DETECT_SCALE).to_pil())
    inside = np.zeros_like(mask)
    inside[int((ys[0] - CELL_MARGIN) * DETECT_SCALE):int((ys[-1] + CELL_MARGIN) * DETECT_SCALE),
           int((xs[0] - CELL_MARGIN) * DETECT_SCALE):int((xs[-1] + CELL_MARGIN) * DETECT_SCALE)] = True
    return int((mask & ~inside).sum())


def crop_png(full_render, box):
    """PNG на изрязаното място (box в точки от горния ляв ъгъл) от страницата, изрисувана в CROP_SCALE; бял фон."""
    left, top, right, bottom = (int(v * CROP_SCALE) for v in box)
    img = full_render.crop((max(0, left - PAD_PX), max(0, top - PAD_PX), min(full_render.width, right + PAD_PX), min(full_render.height, bottom + PAD_PX)))
    out = io.BytesIO()
    img.convert('RGB').save(out, 'PNG')
    return out.getvalue()


OUTSIDE_MIN_PIXELS = 400    # нарисувано извън таблицата с поне толкова точки = картинка извън клетка (непрочетена)


def page_pictures(rpage_no_text, xs, ys):
    """[(ред, колона|None, png|None)] за страница в графичен режим — по един запис на МЯСТО с картинка.
    Мястото се познава от изрисуваната страница (позициите на картинните обекти в такъв файл не са надеждни — част от тях са скрити
    или на друго място), затова и снимката е изрязана от изрисуваната страница: тя е точно това, което се вижда в PDF.
    ред/колона None + png None = нарисувано извън таблицата (непрочетена снимка)."""
    cells, _fills = graphic_cells(rpage_no_text, xs, ys)
    found, full = [], None
    for cell in sorted(cells):
        if full is None:
            full = rpage_no_text.render(scale=CROP_SCALE).to_pil()      # без текста: надписът под/до етикета остава в текста на клетката, не в снимката
        try:
            found.append((cell[0], cell[1], crop_png(full, cells[cell])))
        except Exception as e:
            print(f"PDF: cannot cut a picture out of the page: {e}")
            found.append((cell[0], cell[1], None))
    if graphics_outside_table(rpage_no_text, xs, ys) >= OUTSIDE_MIN_PIXELS:
        found.append((None, None, None))
    return found
