"""Векторен EMF (етикет за опасност от ADN_VOPOG_2015.xls): рисува се вярно; всичко неподдържано -> None (непрочетена снимка)."""
import io
import os
import struct

from PIL import Image, ImageChops

from app.services.emf_vector import render_emf
from app.services.metafile import metafile_to_image

FIX = os.path.join(os.path.dirname(__file__), '..', 'fixtures')


def _rec(rtype, body=b''):
    return struct.pack('<II', rtype, 8 + len(body)) + body


def _emf(*records, bounds=(0, 0, 49, 49)):
    header_body = struct.pack('<4i4i', *bounds, 0, 0, 100, 100) + b' EMF' + b'\0' * 40
    parts = [_rec(1, header_body)] + list(records) + [_rec(14, b'\0' * 12)]
    return b''.join(parts)


def _square(color=0x0000FF):
    brush = _rec(39, struct.pack('<IIII', 1, 0, color, 0))
    select = _rec(37, struct.pack('<I', 1))
    no_pen = _rec(37, struct.pack('<I', 0x80000008))
    pts = [(10, 10), (40, 10), (40, 40), (10, 40)]
    poly = _rec(86, struct.pack('<4iI', 0, 0, 0, 0, len(pts))[:16] + struct.pack('<I', len(pts)) + b''.join(struct.pack('<hh', *p) for p in pts))
    return [brush, select, no_pen, poly]


def _crop(im):
    return im.crop(ImageChops.difference(im, Image.new('RGB', im.size, (255, 255, 255))).getbbox())


def test_real_hazard_label_matches_reference_render():
    data = open(os.path.join(FIX, 'hazard_label.emf'), 'rb').read()
    png, fmt = metafile_to_image(data)
    assert fmt == 'png'
    mine = _crop(Image.open(io.BytesIO(png)).convert('RGB'))
    ref = Image.open(os.path.join(FIX, 'hazard_label_reference.png')).convert('RGB')      # LibreOffice, изрязано по съдържанието
    assert abs(mine.size[0] / mine.size[1] - ref.size[0] / ref.size[1]) < 0.02
    diff = ImageChops.difference(mine.resize(ref.size, Image.LANCZOS), ref).convert('L')
    bad = sum(1 for p in diff.tobytes() if p > 80) / (ref.size[0] * ref.size[1])
    assert bad < 0.01                                          # <1% пиксели с видима разлика (при оригинала ~0.03%)
    colours = {c for _n, c in mine.getcolors(maxcolors=100000) if True}
    assert any(r > 200 and 90 < g < 150 and b < 60 for r, g, b in colours)       # оранжевият фон на етикета


def test_simple_polygon_is_drawn_with_its_colour():
    png, _fmt = render_emf(_emf(*_square(0x0000FF)))           # COLORREF 0x0000FF = червено
    im = Image.open(io.BytesIO(png)).convert('RGB')
    w, h = im.size
    assert im.getpixel((w // 2, h // 2)) == (255, 0, 0) and im.getpixel((2, 2)) == (255, 255, 255)


def test_world_transform_scales_the_shape():
    scale = _rec(36, struct.pack('<6fI', 0.5, 0, 0, 0.5, 0, 0, 4))                  # SET: ×0.5
    png, _ = render_emf(_emf(scale, *_square()))
    im = Image.open(io.BytesIO(png)).convert('RGB')
    w, h = im.size
    assert im.getpixel((int(w * 0.25), int(h * 0.25))) == (255, 0, 0) and im.getpixel((int(w * 0.6), int(h * 0.6))) == (255, 255, 255)


def test_unsupported_content_is_never_guessed():
    assert render_emf(_emf(*_square(), _rec(99))) is None                               # непознат запис
    assert render_emf(_emf(_rec(76, struct.pack('<4i4iI', *(0,) * 8, 0x00CC0020) + b'\0' * 52))) is None        # BitBlt, който променя картинката
    assert render_emf(_emf()) is None                                                    # нищо нарисувано
    emf_plus_only = _rec(70, struct.pack('<I', 16) + b'EMF+' + struct.pack('<HHII', 0x4001, 0, 0, 0))     # EMF+ без обикновен вариант
    assert render_emf(_emf(emf_plus_only, *_square())) is None
    assert render_emf(b'\x01\x00\x00\x00broken') is None


def test_text_that_is_not_blank_is_not_guessed():
    text = _rec(84, struct.pack('<4i', 0, 0, 10, 10) + struct.pack('<Iff', 1, 1, 1) + struct.pack('<2i3I4iI', 0, 0, 1, 76, 0, 0, 0, 10, 10, 0) + 'A'.encode('utf-16-le'))
    assert render_emf(_emf(*_square(), text)) is None
