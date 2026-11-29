import io
import struct

from PIL import Image

from app.services.emf_images import emf_to_image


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
