"""Растерна картинка, вградена във Windows метафайл (EMF/WMF) или обикновен DIB.

Excel записва част от вмъкнатите снимки като EMF/WMF, който само обвива растерна картинка. Тя се изважда директно
(без външни програми): EMF — от EMR_STRETCHDIBITS/EMR_SETDIBITSTODEVICE, WMF — от META_STRETCHDIB/META_DIBSTRETCHBLT.
Чисто векторен EMF (фигури) се рисува от emf_vector.py; ако съдържа нещо, което не се рисува точно (текст, щриховки …), или е WMF без растер -> None (непрочетена снимка, с предупреждение).
"""
import io
import struct
import zlib

EMR_SETDIBITSTODEVICE, EMR_STRETCHDIBITS = 80, 81
META_DIBSTRETCHBLT, META_STRETCHDIB = 0x0B41, 0x0F43
_EMF_SIGNATURE = b' EMF'
_WMF_PLACEABLE = 0x9AC6CDD7


def dib_to_png(dib):
    """DIB без файлов хедър (както го пази Excel за вмъкнати bitmap-и) -> (bytes, 'png') или None."""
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
        print(f"METAFILE: cannot convert DIB: {e}")
        return None


def _bitmap_payload(bmi, bits):
    compression, = struct.unpack_from('<I', bmi, 16)
    if compression == 4:                       # BI_JPEG
        return bits, 'jpg'
    if compression == 5:                       # BI_PNG
        return bits, 'png'
    return dib_to_png(bmi + bits)


def emf_to_image(data):
    """(bytes, fmt) на растерната картинка в EMF или None."""
    pos = 0
    while pos + 8 <= len(data):
        rtype, size = struct.unpack_from('<II', data, pos)
        if size < 8:
            return None
        if rtype in (EMR_STRETCHDIBITS, EMR_SETDIBITSTODEVICE):
            off_bmi, cb_bmi, off_bits, cb_bits = struct.unpack_from('<4I', data, pos + 48)
            bmi = data[pos + off_bmi:pos + off_bmi + cb_bmi]
            bits = data[pos + off_bits:pos + off_bits + cb_bits]
            return _bitmap_payload(bmi, bits)
        pos += size
    from app.services.emf_vector import render_emf         # чисто векторен метафайл (фигури) — рисува се, ако е напълно поддържан
    return render_emf(data)


def wmf_to_image(data):
    """(bytes, fmt) на растерната картинка в WMF или None."""
    pos = 22 if len(data) >= 4 and struct.unpack_from('<I', data, 0)[0] == _WMF_PLACEABLE else 0
    pos += 18                                                       # стандартен WMF хедър
    while pos + 6 <= len(data):
        size_words, func = struct.unpack_from('<IH', data, pos)
        size = size_words * 2
        if size < 6:
            return None
        if func in (META_STRETCHDIB, META_DIBSTRETCHBLT):
            dib = data[pos + (28 if func == META_STRETCHDIB else 26):pos + size]
            return _bitmap_payload(dib[:40], dib[40:]) if len(dib) > 40 and struct.unpack_from('<I', dib, 0)[0] == 40 else None
        pos += size
    return None


def metafile_to_image(data):
    """EMF или WMF (по сигнатурата) -> (bytes, fmt) или None."""
    if len(data) > 44 and data[40:44] == _EMF_SIGNATURE:
        return emf_to_image(data)
    return wmf_to_image(data)


def unpack_blip_metafile(payload):
    """Метафайл от Escher blip (EMF/WMF в .xls): 34-байтов хедър (…, compression на байт 32), после данните (обикновено zlib)."""
    if len(payload) <= 34:
        return None
    compression = payload[32]
    body = payload[34:]
    try:
        return zlib.decompress(body) if compression == 0 else body
    except zlib.error:
        return None
