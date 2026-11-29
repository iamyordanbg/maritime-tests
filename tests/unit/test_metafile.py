import io
import struct

from PIL import Image

from app.services.metafile import emf_to_image, wmf_to_image, metafile_to_image, dib_to_png


def _emf_with_bitmap():
    w = h = 2
    bmi = struct.pack('<IiiHHIIiiII', 40, w, h, 1, 24, 0, 0, 0, 0, 0, 0)
    bits = (b'\x00\x00\xff' * 2 + b'\x00\x00') + (b'\xff\x00\x00' * 2 + b'\x00\x00')   # ред = 8 байта (подравнен)
    head = struct.pack('<II', 1, 88) + b'\x00' * 80
    rec_len = 80 + len(bmi) + len(bits)
    rec = struct.pack('<II', 81, rec_len) + b'\x00' * 40 + struct.pack('<4I', 80, len(bmi), 80 + len(bmi), len(bits)) + b'\x00' * 16
    rec = rec + bmi + bits
    assert len(rec) == rec_len
    return head + rec + struct.pack('<II', 14, 8)


def test_emf_bitmap_is_extracted_as_png():
    payload = emf_to_image(_emf_with_bitmap())
    assert payload and payload[1] == 'png'
    assert Image.open(io.BytesIO(payload[0])).size == (2, 2)


def test_emf_without_bitmap_returns_none():
    assert emf_to_image(struct.pack('<II', 1, 8) + struct.pack('<II', 14, 8)) is None


def _dib(w=2, h=2):
    bmi = struct.pack('<IiiHHIIiiII', 40, w, h, 1, 24, 0, 0, 0, 0, 0, 0)
    return bmi + (b'\x00\x00\xff' * w + b'\x00\x00') * h


def _wmf_with_bitmap(func):
    dib = _dib()
    head_len = 28 if func == 0x0F43 else 26
    rec = struct.pack('<IH', (head_len + len(dib)) // 2, func) + b'\x00' * (head_len - 6) + dib
    header = struct.pack('<HHHHIHIH', 1, 9, 0x300, 0, 0, 0, 0, 0)[:18]
    return header + rec + struct.pack('<IH', 3, 0)


def test_wmf_bitmap_is_extracted_for_both_record_types():
    for func in (0x0F43, 0x0B41):
        payload = wmf_to_image(_wmf_with_bitmap(func))
        assert payload and Image.open(io.BytesIO(payload[0])).size == (2, 2)


def test_placeable_wmf_header_is_skipped():
    placeable = struct.pack('<IHhhhhHI', 0x9AC6CDD7, 0, 0, 0, 10, 10, 96, 0) + b'\x00\x00'
    payload = wmf_to_image(placeable + _wmf_with_bitmap(0x0F43))
    assert payload and payload[1] == 'png'


def test_metafile_to_image_detects_emf_by_signature_and_vector_only_gives_none():
    assert metafile_to_image(_emf_with_bitmap()) is None          # без EMF сигнатура се третира като WMF -> няма растер
    emf = bytearray(_emf_with_bitmap()); emf[40:44] = b' EMF'
    assert metafile_to_image(bytes(emf)) is not None
    assert wmf_to_image(b'\x00' * 10) is None


def test_emf_blip_in_xls_is_decoded():
    import zlib
    from app.services.xls_images import blip_to_image
    emf = bytearray(_emf_with_bitmap()); emf[40:44] = b' EMF'
    packed = zlib.compress(bytes(emf))
    header = struct.pack('<I4i2iI', len(emf), 0, 0, 1, 1, 1, 1, len(packed)) + b'\x00\xfe'          # 34 байта: compression=0 (zlib)
    header = header[:32] + b'\x00' + b'\xfe'
    body = b'\x00' * 16 + header + packed
    blip = struct.pack('<HHI', 0x3D4 << 4, 0xF01A, len(body)) + body
    payload = blip_to_image(blip, 0)
    assert payload and Image.open(io.BytesIO(payload[0])).size == (2, 2)
