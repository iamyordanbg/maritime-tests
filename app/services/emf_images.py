"""Снимки във формат EMF в .xlsx (openpyxl ги пропуска мълчаливо).

Excel записва някои вмъкнати снимки като EMF, който обвива обикновена растерна картинка (запис EMR_STRETCHDIBITS).
Тук тази картинка се изважда директно от файла (без външни програми) и се връща като PNG заедно с анкера ѝ.
"""
import io
import posixpath
import re
import struct
import zipfile
from xml.etree import ElementTree as ET

from app.services.xls_images import _dib_to_png

_NS = {'xdr': 'http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing',
       'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
       'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
_REL_NS = '{http://schemas.openxmlformats.org/package/2006/relationships}'
_R_ID = '{%s}id' % _NS['r']
_R_EMBED = '{%s}embed' % _NS['r']
EMR_STRETCHDIBITS = 81


def emf_to_image(data):
    """(bytes, fmt) на растерната картинка в EMF или None, ако няма такава."""
    pos = 0
    while pos + 8 <= len(data):
        rtype, size = struct.unpack_from('<II', data, pos)
        if size < 8:
            return None
        if rtype == EMR_STRETCHDIBITS:
            off_bmi, cb_bmi, off_bits, cb_bits = struct.unpack_from('<4I', data, pos + 48)
            bmi = data[pos + off_bmi:pos + off_bmi + cb_bmi]
            bits = data[pos + off_bits:pos + off_bits + cb_bits]
            compression, = struct.unpack_from('<I', bmi, 16)
            if compression == 4:                       # BI_JPEG
                return bits, 'jpg'
            if compression == 5:                       # BI_PNG
                return bits, 'png'
            return _dib_to_png(bmi + bits)
        pos += size
    return None


def _rels(zf, path):
    rel_path = posixpath.join(posixpath.dirname(path), '_rels', posixpath.basename(path) + '.rels')
    if rel_path not in zf.namelist():
        return {}
    root = ET.fromstring(zf.read(rel_path))
    base = posixpath.dirname(path)
    return {r.get('Id'): posixpath.normpath(posixpath.join(base, r.get('Target')))
            if not r.get('Target').startswith('/') else r.get('Target').lstrip('/')
            for r in root.findall(_REL_NS + 'Relationship')}


def read_emf_pictures(filepath, sheet_name):
    """[(ред 1-базиран, колона 0-базирана, bytes, fmt)] за EMF снимките на листа с това име."""
    try:
        with zipfile.ZipFile(filepath) as zf:
            wb_rels = _rels(zf, 'xl/workbook.xml')
            sheet_path = next((wb_rels[s.get(_R_ID)] for s in ET.fromstring(zf.read('xl/workbook.xml')).iter(
                '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheet') if s.get('name') == sheet_name), None)
            if not sheet_path:
                return []
            drawing_path = next((t for t in _rels(zf, sheet_path).values() if '/drawings/' in t), None)
            if not drawing_path:
                return []
            media = _rels(zf, drawing_path)
            found = []
            for anchor in ET.fromstring(zf.read(drawing_path)):
                blip = anchor.find('.//a:blip', _NS)
                frm = anchor.find('xdr:from', _NS)
                if blip is None or frm is None:
                    continue
                target = media.get(blip.get(_R_EMBED), '')
                if not re.search(r'\.(emf)$', target, re.I):
                    continue
                payload = emf_to_image(zf.read(target))
                if payload:
                    found.append((int(frm.find('xdr:row', _NS).text) + 1, int(frm.find('xdr:col', _NS).text), *payload))
            print(f"EMF-IMAGES: {len(found)} read")
            return found
    except Exception as e:
        print(f"EMF-IMAGES: cannot read: {e}")
        return []
