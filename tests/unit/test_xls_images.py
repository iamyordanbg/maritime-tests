"""Снимки от стар .xls: четене от OfficeArt слоя и свързване с въпросите (нещо, което xlrd не умее)."""
import os
import struct
from app.routes.admin_tests_mgmt import parse_xls_colors
from app.services.test_import_images import collect_images
from app.services.xls_images import extract_xls_images, blip_to_image

FIXTURE = os.path.join(os.path.dirname(__file__), '..', 'fixtures', 'xls_with_images.xls')


def _blip(rtype, inst, payload, uids=1):
    body = b'\x11' * (16 * uids) + b'\xff' + payload
    return struct.pack('<HHI', inst << 4, rtype, len(body)) + body


def test_blip_decoding_jpeg_png_one_and_two_uids():
    assert blip_to_image(_blip(0xF01D, 0x46A, b'JPEGDATA'), 0) == (b'JPEGDATA', 'jpg')
    assert blip_to_image(_blip(0xF01D, 0x46B, b'JPEGDATA', uids=2), 0) == (b'JPEGDATA', 'jpg')
    assert blip_to_image(_blip(0xF01E, 0x6E0, b'PNGDATA'), 0) == (b'PNGDATA', 'png')
    assert blip_to_image(_blip(0xF01E, 0x6E1, b'PNGDATA', uids=2), 0) == (b'PNGDATA', 'png')


def test_blip_unsupported_type_is_skipped():
    assert blip_to_image(_blip(0xF01A, 0x3D4, b'EMFDATA'), 0) is None      # EMF
    assert blip_to_image(b'', 0) is None


def test_extract_images_from_real_xls():
    found = extract_xls_images(FIXTURE)
    assert [row for row, _, _, _ in found] == [2, 4]                          # 0-базирани: A3 и A5
    assert all(fmt == 'png' and data[:4] == b'\x89PNG' and col == 0 for _, data, fmt, col in found)


def test_parse_attaches_images_to_the_right_questions():
    qs = parse_xls_colors(FIXTURE)
    by_text = {q['question']: q for q in qs}
    assert by_text['Picture question'].get('has_image') and by_text['Second picture'].get('has_image')
    assert not by_text['Plain question'].get('has_image') and not by_text['Another plain'].get('has_image')
    imgs = collect_images(qs)
    assert len(imgs) == 2 and {i for i, _ in imgs} == {by_text['Picture question']['id'], by_text['Second picture']['id']}
    assert by_text['Picture question']['options'][1]['isCorrect']           # цветът на шрифта продължава да работи


def test_unreadable_file_returns_no_images_without_crashing(tmp_path):
    p = tmp_path / 'bad.xls'
    p.write_bytes(b'not an excel file')
    assert extract_xls_images(str(p)) == []


def test_shapes_stored_as_continue_after_obj_are_drawing_records():
    """Excel записва фигурите след първите като CONTINUE веднага след OBJ; CONTINUE след TXO (текст) не е фигура."""
    from app.services.xls_images import BIFF_CONTINUE, BIFF_DRAWING, BIFF_OBJ, _is_drawing_record
    recs = [(BIFF_DRAWING, 0, 0), (BIFF_OBJ, 0, 0), (BIFF_CONTINUE, 0, 0), (0x01B6, 0, 0), (BIFF_CONTINUE, 0, 0)]
    assert [_is_drawing_record(recs, k) for k in range(5)] == [True, False, True, False, False]
