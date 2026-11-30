"""Един формат за снимките при качване (без загуба на качество).

JPEG и PNG се запазват байт по байт (нищо не се прекомпресира). Всичко останало (GIF, BMP, WEBP, TIFF ...)
се превръща в PNG — формат без загуба, който всеки браузър показва. Анимиран GIF -> първият кадър.
"""
import io

from PIL import Image

PNG_MAGIC = b'\x89PNG\r\n\x1a\n'
JPEG_MAGIC = b'\xff\xd8'


def prepare_image(data):
    """(bytes, 'jpg'|'png'). Ако Pillow не може да прочете снимката, остава както е (като досега)."""
    if data[:2] == JPEG_MAGIC:
        return data, 'jpg'
    if data[:8] == PNG_MAGIC:
        return data, 'png'
    try:
        img = Image.open(io.BytesIO(data))
        img.seek(0)
        if img.mode in ('P', 'PA') or 'transparency' in img.info:
            img = img.convert('RGBA')
        elif img.mode not in ('RGB', 'RGBA', 'L', 'LA'):
            img = img.convert('RGB')
        out = io.BytesIO()
        img.save(out, 'PNG')
        return out.getvalue(), 'png'
    except Exception as e:
        print(f"IMAGES: cannot convert picture to PNG, kept as is: {e}")
        return data, 'png'
