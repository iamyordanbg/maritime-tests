import io
import struct
import zipfile

import openpyxl
from openpyxl.drawing.image import Image as XImage
from PIL import Image

from app.services.xlsx_pictures import count_pictures, read_metafile_pictures


def _emf_header():
    """EMF хедър с валидни bounds/frame (openpyxl/Pillow го отварят при зареждане на файла)."""
    head = bytearray(struct.pack('<II', 1, 88) + b'\x00' * 80)
    head[8:24] = struct.pack('<4i', 0, 0, 10, 10)
    head[24:40] = struct.pack('<4i', 0, 0, 100, 100)
    head[40:44] = b' EMF'
    return bytes(head)


def _emf_with_bitmap():
    bmi = struct.pack('<IiiHHIIiiII', 40, 2, 2, 1, 24, 0, 0, 0, 0, 0, 0)
    bits = (b'\x00\x00\xff' * 2 + b'\x00\x00') * 2
    head = _emf_header()
    rec_len = 80 + len(bmi) + len(bits)
    rec = struct.pack('<II', 81, rec_len) + b'\x00' * 40 + struct.pack('<4I', 80, len(bmi), 80 + len(bmi), len(bits)) + b'\x00' * 16
    return head + rec + bmi + bits + struct.pack('<II', 14, 8)


def _xlsx_with(tmp_path, media_name, media_bytes):
    """xlsx с една снимка на B5, чиято медия е подменена с media_bytes под име media_name."""
    png = io.BytesIO(); Image.new('RGB', (4, 4), 'red').save(png, 'PNG'); png.seek(0)
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(['QUESTION', 'ANSWER_1', 'ANSWER_2', 'ANSWER_3', 'ANSWER_4'])
    ws.append(['Q one', 'a1', 'a2', 'a3', 'a4'])
    ws.append(['Q two', 'b1', 'b2', 'b3', 'b4'])
    img = XImage(png); ws.add_image(img, 'B5')
    src = tmp_path / 'src.xlsx'; wb.save(src)
    out = tmp_path / 'out.xlsx'
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(out, 'w') as zout:
        for name in zin.namelist():
            data = zin.read(name)
            if name == 'xl/media/image1.png':
                name, data = 'xl/media/' + media_name, media_bytes
            if name == 'xl/drawings/_rels/drawing1.xml.rels':
                data = data.replace(b'image1.png', media_name.encode())
            zout.writestr(name, data)
    return str(out)


def test_emf_picture_is_read_from_xlsx_and_counted(tmp_path):
    path = _xlsx_with(tmp_path, 'image1.emf', _emf_with_bitmap())
    found = read_metafile_pictures(path)
    assert len(found) == 1 and found[0][0] == 5 and found[0][1] == 1 and found[0][3] == 'png'
    assert count_pictures(path) == 1


def test_plain_png_is_not_returned_by_metafile_reader_but_is_counted(tmp_path):
    path = _xlsx_with(tmp_path, 'image1.png', b'\x89PNG')
    assert read_metafile_pictures(path) == [] and count_pictures(path) == 1


def test_vector_only_emf_is_counted_but_not_read(tmp_path):
    path = _xlsx_with(tmp_path, 'image1.emf', _emf_header() + struct.pack('<II', 14, 8))
    assert read_metafile_pictures(path) == [] and count_pictures(path) == 1


def test_file_without_pictures_counts_zero(tmp_path):
    wb = openpyxl.Workbook(); p = tmp_path / 'plain.xlsx'; wb.save(p)
    assert count_pictures(str(p)) == 0 and read_metafile_pictures(str(p)) == []
