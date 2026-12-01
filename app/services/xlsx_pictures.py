"""Снимки в .xlsx, които openpyxl не чете (EMF/WMF), и общият брой снимки в листа.

openpyxl пропуска EMF/WMF мълчаливо. Тук те се четат директно от zip-а на файла (растерът вътре в метафайла — виж
metafile.py), а count_pictures() брои ВСИЧКИ снимки на листа, за да може качването да предупреди за непрочетените,
вместо да ги губи тихо.
"""
import posixpath
import re
import zipfile
from xml.etree import ElementTree as ET

from app.services.metafile import metafile_to_image
from app.services.picture_position import EMU_PER_PX, located

_NS = {'xdr': 'http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing',
       'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
_MAIN = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
_REL_NS = '{http://schemas.openxmlformats.org/package/2006/relationships}'
_R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
_METAFILE = re.compile(r'\.(emf|wmf)$', re.I)


def _rels(zf, path):
    rel_path = posixpath.join(posixpath.dirname(path), '_rels', posixpath.basename(path) + '.rels')
    if rel_path not in zf.namelist():
        return {}
    base = posixpath.dirname(path)
    return {r.get('Id'): (r.get('Target').lstrip('/') if r.get('Target').startswith('/')
                          else posixpath.normpath(posixpath.join(base, r.get('Target'))))
            for r in ET.fromstring(zf.read(rel_path)).findall(_REL_NS + 'Relationship')}


def _sheet_drawing(zf, sheet_name):
    """(път на drawing xml, {rId: път на медиен файл}) за листа; sheet_name=None -> активният лист. Иначе (None, {})."""
    workbook = ET.fromstring(zf.read('xl/workbook.xml'))
    sheets = list(workbook.iter(_MAIN + 'sheet'))
    if sheet_name is None:
        view = next(workbook.iter(_MAIN + 'workbookView'), None)
        active = int(view.get('activeTab', 0)) if view is not None else 0
        sheet = sheets[active] if active < len(sheets) else None
    else:
        sheet = next((s for s in sheets if s.get('name') == sheet_name), None)
    if sheet is None:
        return None, {}
    sheet_path = _rels(zf, 'xl/workbook.xml').get(sheet.get(_R + 'id'))
    drawing = next((t for t in _rels(zf, sheet_path).values() if '/drawings/' in t), None) if sheet_path else None
    return (drawing, _rels(zf, drawing)) if drawing else (None, {})


def _extent(anchor, frm):
    """extent на снимка от drawing XML (виж picture_position): от ъгъл до ъгъл или ъгъл + височина (xdr:ext cy)."""
    def off(node):
        n = node.find('xdr:rowOff', _NS)
        return int(n.text) / EMU_PER_PX if n is not None and n.text else 0
    try:
        top = (int(frm.find('xdr:row', _NS).text) + 1, off(frm))
        to = anchor.find('xdr:to', _NS)
        if to is not None:
            return top + (int(to.find('xdr:row', _NS).text) + 1, off(to), 'px')
        ext = anchor.find('xdr:ext', _NS)
        return top + (None, int(ext.get('cy')) / EMU_PER_PX, 'px') if ext is not None else None
    except (TypeError, ValueError, AttributeError):
        return None


def read_metafile_pictures(filepath, sheet_name=None):
    """[(ред 1-базиран, колона 0-базирана, bytes, fmt)] за EMF/WMF снимките на листа (който растерът вътре е четим)."""
    try:
        with zipfile.ZipFile(filepath) as zf:
            drawing, media = _sheet_drawing(zf, sheet_name)
            if not drawing:
                return []
            found = []
            for anchor in ET.fromstring(zf.read(drawing)):
                blip = anchor.find('.//a:blip', _NS)
                frm = anchor.find('xdr:from', _NS)
                if blip is None or frm is None:
                    continue
                target = media.get(blip.get(_R + 'embed'), '')
                if not _METAFILE.search(target):
                    continue
                payload = metafile_to_image(zf.read(target))
                if payload:
                    found.append(located((int(frm.find('xdr:row', _NS).text) + 1, int(frm.find('xdr:col', _NS).text), *payload),
                                         _extent(anchor, frm)))
            print(f"METAFILE-IMAGES: {len(found)} read")
            return found
    except Exception as e:
        print(f"METAFILE-IMAGES: cannot read: {e}")
        return []


def count_pictures(filepath, sheet_name=None):
    """Брой снимки в листа според самия файл (независимо дали са четими) или None, ако не може да се определи."""
    try:
        with zipfile.ZipFile(filepath) as zf:
            drawing, _media = _sheet_drawing(zf, sheet_name)
            if not drawing:
                return 0
            return sum(1 for anchor in ET.fromstring(zf.read(drawing)) if anchor.find('.//xdr:pic', _NS) is not None)
    except Exception as e:
        print(f"METAFILE-IMAGES: cannot count: {e}")
        return None
