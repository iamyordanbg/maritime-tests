"""Снимки от стар .xls (BIFF8) файл.

xlrd не чете снимки, а .xlsx пътят (openpyxl) не важи за .xls. Затова тук се чете директно вграденият
OfficeArt слой на файла:
  * MSODRAWINGGROUP (0x00EB, + CONTINUE 0x003C) съдържа BStore със самите снимки (BSE записи, подредени);
  * MSODRAWING (0x00EC) на листа съдържа фигурите: всяка снимка има индекс към BSE (property 0x0104, 1-based)
    и ClientAnchor с реда, на който е закачена.
extract_xls_images() връща [(ред_0_базиран, bytes, 'jpg'|'png', колона_0_базирана)] за ПЪРВИЯ лист
(редът е 0-базиран, затова извикващият добавя +1 за ред в листа).
"""
import io
import struct

BIFF_BOF, BIFF_CONTINUE, BIFF_DRAWING_GROUP, BIFF_DRAWING = 0x0809, 0x003C, 0x00EB, 0x00EC
ESCHER_BSE, ESCHER_OPT, ESCHER_CLIENT_ANCHOR = 0xF007, 0xF00B, 0xF010
BLIP_JPEG, BLIP_PNG, BLIP_DIB = 0xF01D, 0xF01E, 0xF01F
PIB = 0x0104            # property: индекс на снимката в BStore (1-based)
BSE_HEADER = 36


def _escher_walk(buf, start, end, out):
    """Плосък списък (type, instance, body_offset, length) на всички Escher записи (контейнерите — рекурсивно)."""
    p = start
    while p + 8 <= end:
        ver_inst, rtype, length = struct.unpack_from('<HHI', buf, p)
        body = p + 8
        out.append((rtype, ver_inst >> 4, body, length))
        if ver_inst & 0xF == 0xF:
            _escher_walk(buf, body, min(body + length, end), out)
        p = body + length
    return out


def blip_to_image(buf, offset):
    """Декодира Escher blip запис на offset -> (bytes, fmt) или None (EMF/WMF/PICT не се поддържат)."""
    if offset + 8 > len(buf):
        return None
    ver_inst, rtype, length = struct.unpack_from('<HHI', buf, offset)
    inst, body = ver_inst >> 4, offset + 8
    if rtype not in (BLIP_JPEG, BLIP_PNG, BLIP_DIB):
        return None
    two_uids = inst in (0x46B, 0x6E3, 0x6E1, 0x7A9)
    data = buf[body + (32 if two_uids else 16) + 1: body + length]
    if rtype == BLIP_JPEG:
        return data, 'jpg'
    if rtype == BLIP_PNG:
        return data, 'png'
    return _dib_to_png(data)


def _dib_to_png(dib):
    """DIB без файлов хедър (както го пази Excel за вмъкнати bitmap-и) -> PNG."""
    try:
        from PIL import Image
        hdr, = struct.unpack_from('<I', dib, 0)
        bitcount, = struct.unpack_from('<H', dib, 14)
        used, = struct.unpack_from('<I', dib, 32)
        palette = (used or (1 << bitcount)) * 4 if bitcount <= 8 else 0
        bmp = b'BM' + struct.pack('<IHHI', 14 + len(dib), 0, 0, 14 + hdr + palette) + dib
        out = io.BytesIO()
        Image.open(io.BytesIO(bmp)).convert('RGB').save(out, 'PNG')
        return out.getvalue(), 'png'
    except Exception as e:
        print(f"XLS-IMAGES: cannot convert DIB: {e}")
        return None


def _records(stream):
    pos = 0
    while pos + 4 <= len(stream):
        rtype, length = struct.unpack_from('<HH', stream, pos)
        yield rtype, pos + 4, length
        pos += 4 + length


def _merged(stream, recs, k):
    """Данните на запис k + всички CONTINUE след него."""
    parts = [stream[recs[k][1]: recs[k][1] + recs[k][2]]]
    j = k + 1
    while j < len(recs) and recs[j][0] == BIFF_CONTINUE:
        parts.append(stream[recs[j][1]: recs[j][1] + recs[j][2]])
        j += 1
    return b''.join(parts)


def extract_xls_images(filepath, sheet_index=0):
    """[(row0, bytes, fmt, col)] за снимките на листа с този пореден номер (по подразбиране първия). При проблем връща [] (импортът на текста не се чупи)."""
    try:
        from xlrd import compdoc
        import sys
        with open(filepath, 'rb') as f:
            doc = compdoc.CompDoc(f.read(), sys.stdout, 0)
        stream = doc.get_named_stream('Workbook') or doc.get_named_stream('Book')
        if not stream:
            return []
        recs = list(_records(stream))

        group = b''.join(_merged(stream, recs, k) for k, r in enumerate(recs) if r[0] == BIFF_DRAWING_GROUP)
        blips = []
        for rtype, _inst, body, length in _escher_walk(group, 0, len(group), []):
            if rtype == ESCHER_BSE:
                blips.append(blip_to_image(group, body + BSE_HEADER + group[body + 33]) if length > BSE_HEADER else None)

        found, bof = [], 0
        for k, (rtype, _off, _len) in enumerate(recs):
            if rtype == BIFF_BOF:
                bof += 1
            elif rtype == BIFF_DRAWING and bof == sheet_index + 2:      # bof 1 = глобалните данни, 2 = първият лист
                d = _merged(stream, recs, k)
                shapes = _escher_walk(d, 0, len(d), [])
                anchor = next((struct.unpack_from('<4H', d, b + 2) for t, _i, b, _l in shapes
                               if t == ESCHER_CLIENT_ANCHOR), None)          # (colL, dxL, rwT, dyT)
                row = anchor[2] if anchor else None
                col = anchor[0] if anchor else None
                pib = next((v for t, i, b, _l in shapes if t == ESCHER_OPT
                            for a, v in (struct.unpack_from('<HI', d, b + 6 * n) for n in range(i))
                            if a & 0x3FFF == PIB), None)
                if row is not None and pib and 0 < pib <= len(blips) and blips[pib - 1]:
                    found.append((row, blips[pib - 1][0], blips[pib - 1][1], col))
        print(f"XLS-IMAGES: {len(found)} images read from {len(blips)} stored")
        return found
    except Exception as e:
        print(f"XLS-IMAGES: cannot read images: {e}")
        return []
