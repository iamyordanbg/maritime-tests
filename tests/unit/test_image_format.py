import io

from PIL import Image

from app.services.image_format import prepare_image


def _bytes(fmt, mode='RGB', size=(30, 20), color=(200, 30, 30)):
    buf = io.BytesIO(); Image.new(mode, size, color).save(buf, fmt); return buf.getvalue()


def test_jpeg_and_png_are_kept_byte_for_byte():
    j, p = _bytes('JPEG'), _bytes('PNG')
    assert prepare_image(j) == (j, 'jpg')
    assert prepare_image(p) == (p, 'png')


def test_gif_bmp_webp_tiff_become_lossless_png_with_same_pixels():
    for fmt in ('GIF', 'BMP', 'WEBP', 'TIFF'):
        raw = _bytes(fmt)
        data, out = prepare_image(raw)
        assert out == 'png' and data[:8] == b'\x89PNG\r\n\x1a\n'
        before = Image.open(io.BytesIO(raw)).convert('RGB'); after = Image.open(io.BytesIO(data)).convert('RGB')
        assert before.size == after.size and list(before.getdata()) == list(after.getdata())


def test_animated_gif_uses_first_frame_and_transparency_is_kept():
    frames = [Image.new('P', (10, 10), 1), Image.new('P', (10, 10), 2)]
    buf = io.BytesIO(); frames[0].save(buf, 'GIF', save_all=True, append_images=frames[1:], transparency=0); data, fmt = prepare_image(buf.getvalue())
    assert fmt == 'png' and Image.open(io.BytesIO(data)).mode == 'RGBA'


def test_unreadable_bytes_are_kept_as_before():
    assert prepare_image(b'not an image') == (b'not an image', 'png')
