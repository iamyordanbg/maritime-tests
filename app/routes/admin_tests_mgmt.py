"""
app/routes/admin_tests_mgmt.py
================================
Admin: Tests upload/edit/delete/questions — extraction-нат от admin.py
(Group A audit, File Limits).
"""
from flask import Blueprint, render_template, request, session, jsonify, current_app
from werkzeug.utils import secure_filename
from app.extensions import db
from app.models.test import Test
from app.utils.decorators import admin_required
from app.utils.images import inject_images, save_test_images
from app.services.test_deletion import delete_test_completely
import os, json, base64
import tempfile
import xlrd

admin_tests_mgmt = Blueprint("admin_tests_mgmt", __name__, url_prefix="/admin")


from app.services.test_import_images import mark_correct_by_bold
from app.services.question_review import import_notes, saved_notes


UPLOAD_SUFFIXES = ('.xls', '.xlsx', '.pdf')


def upload_suffix(file):
    """Разширението от истинското име на файла (secure_filename маха кирилицата и може да изхвърли и самото разширение)."""
    return os.path.splitext(file.filename or '')[1].lower()


def parse_xls_colors(filepath, sheet=None):
    """Чете XLS/XLSX и открива верни отговори по цвят на шрифта.
    sheet — индекс на лист (0 = първия); без него се чете листът, който е отворен във файла."""
    if filepath.lower().endswith('.pdf'):          # PDF има собствен четец; Excel кодът по-долу не се променя
        from app.services.pdf_import import parse_pdf
        return parse_pdf(filepath, sheet)
    OPT_LETTERS = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h']
    from app.services.test_import_images import ParsedQuestions
    questions = ParsedQuestions()

    if filepath.endswith('.xlsx'):
        from app.services.xlsx_rich import open_workbook, rich_marked_cells
        wb = open_workbook(filepath)
        ws = wb.active if sheet is None else wb.worksheets[sheet]

        # Файл с отделна колона за снимки пред въпроса (ИЗОБРАЖЕНИЕ | QUESTION | ANSWER_1..): отделно четене,
        # старият формат (въпрос в колона A) продължава по-долу непроменен.
        from app.services.test_import_images import detect_layout, parse_image_layout
        _layout = detect_layout(ws)
        if _layout:
            from app.services.xlsx_pictures import read_metafile_pictures, count_pictures
            from app.services.text_boxes import xlsx_text_boxes
            _parsed = parse_image_layout(ws, _layout, read_metafile_pictures(filepath, ws.title), xlsx_text_boxes(filepath, ws.title))
            questions.extend(_parsed)
            questions.picture_stats = _parsed.picture_stats
            questions.text_box_stats, questions.text_boxes_in_file = _parsed.text_box_stats, _parsed.text_boxes_in_file
            questions.no_correct, questions.few_answers, questions.joined_rows = _parsed.no_correct, _parsed.few_answers, _parsed.joined_rows
            questions.merged_places, questions.conflicts = _parsed.merged_places, _parsed.conflicts
            questions.pictures_in_file = count_pictures(filepath, ws.title)
            return questions

        # ВСИЧКИ снимки на листа (openpyxl + EMF, които openpyxl не чете) като (ред, колона, bytes)
        from app.services.xlsx_pictures import read_metafile_pictures
        from app.services.test_import_images import sheet_pictures
        _pictures = sheet_pictures(ws, read_metafile_pictures(filepath, ws.title))
        print(f"PARSE: Found {len(_pictures)} pictures in worksheet")

        q_rows_found = []
        from app.services.test_import_images import first_data_row
        _head = [[c.value for c in r] for r in ws.iter_rows(min_row=1, max_row=5)]
        _first = first_data_row(_head) + 1                  # 1-базиран ред на първия въпрос
        from app.services.test_import_images import old_format_columns
        _qcol, _acols, _by_header = old_format_columns(_head[_first - 2] if _first >= 2 else None, ws.max_column)
        from app.services.test_import_images import correct_answer_column
        from app.services.pdf_correct_column import reconcile
        _ccol = correct_answer_column(_head[_first - 2]) if _by_header and _first >= 2 else None
        from app.services.pdf_correct_column import category_column
        _catcol = category_column([_head[_first - 2]], 0, _qcol) if _by_header and _first >= 2 else None     # „Category“ -> етикет (apply_category_tags)
        from app.services.number_column import numbered_layout
        _num = None if _by_header else numbered_layout(list(ws.iter_rows(values_only=True)), ws.max_column, _first - 1)
        if _num:                                    # колона A = номера, въпросът е в B (без заглавен ред)
            _first, _qcol, _acols, _by_header = _num[0] + 1, _num[1], _num[2], True
        # снимка в колона на отговор = снимка на ТОЗИ отговор (ред, колона); всички останали — снимки на въпроса
        from app.services.text_boxes import xlsx_text_boxes, attach_text_boxes
        _boxes = xlsx_text_boxes(filepath, ws.title)
        from app.services.row_blocks import xlsx_blocks, join_text
        from app.services.test_import_images import is_marked_font
        from app.services.question_review import few_answers
        _rich = rich_marked_cells(filepath, ws.title)     # оцветена само част от текста на клетката (шрифтът на клетката е черен)
        _blocks = xlsx_blocks(ws, _qcol, _acols, _first, {(_r, _c) for _r, _c, *_x in [*_pictures, *(_boxes or ())]})   # двуредов въпрос = един
        from app.services.picture_position import place_pictures, xlsx_axis
        from app.services.row_blocks import question_rows
        _qtext = lambda r: bool(str(ws.cell(r, _qcol + 1).value or '').strip())
        _pictures = place_pictures(_pictures, question_rows(_first, ws.max_row, _qtext, _blocks), _blocks, xlsx_axis(ws))   # там, където се виждат
        _boxes = None if _boxes is None else _blocks.remap(_boxes)
        _ans_cells = {(_r, _c) for _r, _c, _d in _pictures if _by_header and _c in _acols}
        _ans_cells |= {(_r, _c) for _r, _c, _t in (_boxes or ()) if _c in _acols}      # отговор само с текстова кутийка
        for r_idx, row in enumerate(ws.iter_rows(min_row=_first), start=_first):
            if r_idx in _blocks.continued:
                continue                                    # продължение на въпроса от горния ред
            _rows = _blocks.rows_of(r_idx)
            q_text = join_text(ws.cell(x, _qcol + 1).value for x in _rows)
            if not q_text:
                continue
            q_rows_found.append(r_idx)
            options = []
            opt_idx = 0

            for _ai, _ci in ((k, i) for k, i in enumerate(_acols) if i < ws.max_column):
                cells = [ws.cell(x, _ci + 1) for x in _rows]
                text = join_text(c.value for c in cells)
                if not text and (r_idx, _ci) not in _ans_cells:
                    continue
                options.append({
                    'letter': OPT_LETTERS[opt_idx] if opt_idx < len(OPT_LETTERS) else 'x',
                    'text': text,
                    'isCorrect': any(is_marked_font(c) or (c.row, _ci) in _rich for c in cells if c.value or c.row == r_idx),
                    '_bold': any(bool(c.font and c.font.bold) for c in cells if c.value or c.row == r_idx),
                    '_ai': _ai
                })
                opt_idx += 1

            mark_correct_by_bold(options)
            q_id = len(questions) + 1  # 1, 2, 3... последователно
            _conflict = reconcile(options, row[_ccol].value, q_id, r_idx) if _ccol is not None and _ccol < len(row) else None
            q = {'id': q_id, 'question': q_text, 'options': options}
            _cat = str(row[_catcol].value or '').strip() if _catcol is not None and _catcol < len(row) else ''
            if _cat:
                q['category'] = _cat
            questions.append(q)
            if _conflict:
                questions.add_conflict(q, _conflict)            # отбелязаното остава; въпросът се показва за проверка
            if len(_rows) > 1:
                questions.joined_rows.append({'id': q_id, 'rows': _rows})
            if options and not any(o['isCorrect'] for o in options):
                questions.mark_no_correct(q, r_idx)         # без верен: качва се, отбелязва се ръчно (не се налучква)
        questions.few_answers = few_answers(questions, q_rows_found)

        print(f"PARSE: Question rows found: {q_rows_found}")
        # ВСИЧКИ снимки се свързват с въпросите/отговорите (най-близкия предхождащ ред; няколко на едно място се слепват)
        from app.services.test_import_images import attach_pictures
        from app.services.xlsx_pictures import count_pictures
        questions.picture_stats = attach_pictures(questions, q_rows_found, _pictures, _acols if _by_header else (), '_ai')
        questions.pictures_in_file = count_pictures(filepath, ws.title)
        questions.text_box_stats = attach_text_boxes(questions, q_rows_found, _boxes, _acols, '_ai')
        questions.text_boxes_in_file = None if _boxes is None else len(_boxes)

    else:
        # XLS - използваме xlrd
        wb = xlrd.open_workbook(filepath, formatting_info=True)
        # Чете се листът, който е отворен във файла (както при .xlsx — wb.active); ако няма такъв — първият
        _sheet_idx = sheet if sheet is not None else next((i for i, sh in enumerate(wb.sheets()) if sh.sheet_selected), 0)
        ws = wb.sheet_by_index(_sheet_idx)
        q_rows_found = []

        from app.services.test_import_images import first_data_row
        _head = [ws.row_values(i) for i in range(min(5, ws.nrows))]
        _first = first_data_row(_head)
        from app.services.test_import_images import old_format_columns, is_marked_xls_colour
        _qcol, _acols, _by_header = old_format_columns(_head[_first - 1] if 1 <= _first <= len(_head) else None, ws.ncols)
        from app.services.test_import_images import correct_answer_column
        from app.services.pdf_correct_column import reconcile
        _ccol = correct_answer_column(_head[_first - 1]) if _by_header and 1 <= _first <= len(_head) else None
        from app.services.pdf_correct_column import category_column
        _catcol = category_column([_head[_first - 1]], 0, _qcol) if _by_header and 1 <= _first <= len(_head) else None
        from app.services.number_column import numbered_layout
        _num = None if _by_header else numbered_layout([ws.row_values(i) for i in range(ws.nrows)], ws.ncols, _first)
        if _num:                                    # колона A = номера, въпросът е в B (без заглавен ред)
            (_first, _qcol, _acols), _by_header = _num, True
        from app.services.xls_images import xls_pictures
        _found, _total_pictures = xls_pictures(filepath, _sheet_idx)
        _pictures = [(row0 + 1, col, data) for row0, data, _fmt_unused, col in _found]
        # снимка в колона на отговор = снимка на ТОЗИ отговор (ред, колона); всички останали — снимки на въпроса
        from app.services.text_boxes import xls_text_boxes, attach_text_boxes
        _boxes = xls_text_boxes(filepath, _sheet_idx)
        from app.services.row_blocks import xls_blocks, join_text
        from app.services.question_review import few_answers
        _blocks = xls_blocks(wb, ws, _qcol, _acols, _first, {(_r, _c) for _r, _c, *_x in [*_pictures, *(_boxes or ())]})   # двуредов въпрос = един
        _pictures = _blocks.remap(_pictures)       # .xls: редът е закачането (отместването на снимките в .xls не е проверено)
        _boxes = None if _boxes is None else _blocks.remap(_boxes)
        ans_cells = {(_r, _c) for _r, _c, _d in _pictures if _by_header and _c in _acols}
        ans_cells |= {(_r, _c) for _r, _c, _t in (_boxes or ()) if _c in _acols}       # отговор само с текстова кутийка
        for r in range(_first, ws.nrows):
            if r + 1 in _blocks.continued:
                continue                                    # продължение на въпроса от горния ред
            _rows = _blocks.rows_of(r + 1)                  # 1-базирани редове на въпроса и продължението му
            q_text = join_text(ws.cell(x - 1, _qcol).value for x in _rows)
            if not q_text:
                continue
            q_rows_found.append(r + 1)          # 1-базиран ред в листа (като при .xlsx)
            options = []
            opt_idx = 0

            for _ai, c in enumerate(_acols):
                text = join_text(ws.cell(x - 1, c).value for x in _rows)
                has_img = (r + 1, c) in ans_cells
                if not text and not has_img:
                    continue
                fonts = [wb.font_list[wb.xf_list[ws.cell_xf_index(x - 1, c)].font_index]
                         for x in _rows if str(ws.cell(x - 1, c).value or '').strip() or x == r + 1]
                options.append({
                    'letter': OPT_LETTERS[opt_idx] if opt_idx < len(OPT_LETTERS) else 'x',
                    'text': text,
                    'isCorrect': any(is_marked_xls_colour(f.colour_index) for f in fonts),
                    '_bold': any(bool(f.bold) or f.weight >= 700 for f in fonts),
                    '_ai': _ai
                })
                opt_idx += 1

            mark_correct_by_bold(options)
            q = {'id': len(questions) + 1, 'question': q_text, 'options': options}
            _cat = str(ws.cell(r, _catcol).value or '').strip() if _catcol is not None else ''
            if _cat:
                q['category'] = _cat
            _conflict = reconcile(options, ws.cell(r, _ccol).value, q['id'], r + 1) if _ccol is not None else None
            questions.append(q)
            if _conflict:
                questions.add_conflict(q, _conflict)            # отбелязаното остава; въпросът се показва за проверка
            if len(_rows) > 1:
                questions.joined_rows.append({'id': q['id'], 'rows': _rows})
            if options and not any(o['isCorrect'] for o in options):
                questions.mark_no_correct(q, r + 1)         # без верен: качва се, отбелязва се ръчно (не се налучква)
        questions.few_answers = few_answers(questions, q_rows_found)

        # Снимките в .xls не се четат от xlrd — вземат се директно от файла и се свързват както при .xlsx
        from app.services.test_import_images import attach_pictures
        questions.picture_stats = attach_pictures(questions, q_rows_found, _pictures, _acols if _by_header else (), '_ai')
        questions.pictures_in_file = _total_pictures
        questions.text_box_stats = attach_text_boxes(questions, q_rows_found, _boxes, _acols, '_ai')
        questions.text_boxes_in_file = None if _boxes is None else len(_boxes)

    for q in questions:
        for o in q['options']:
            o.pop('_bold', None)
            o.pop('_ai', None)
    return questions

from app.utils.images import inject_images, save_test_images, copy_test_images


from app.services.test_levels import expand_levels, apply_level_choice, invalid_levels
from app.services.administration import is_valid as is_valid_administration, has_tonnage
from app.services.question_tag import apply_category_tags
from app.services.us_deck import clean_codes, dump_codes, load_codes, AREAS as US_AREAS, AREA_LABELS as US_AREA_LABELS
from app.services.tonnage import is_valid_choice as is_valid_tonnage, expand_tonnages, TONNAGES, TONNAGE_CHOICES


def create_tests_for_levels(title, category, level, questions, images, tonnage, administration, exam_codes=None):
    """Създава по един Test за всяка реална комбинация ниво × тонаж (комбинирана опция -> няколко) и записва снимките им."""
    questions = apply_category_tags(questions, administration)       # колоната „Category“ -> етикет (само MA USA)
    combos = [(lv, tn) for lv in expand_levels(level) for tn in expand_tonnages(tonnage)]
    levels = [lv for lv, _tn in combos]
    tests = []
    for lv, tn in combos:
        test = Test(title=title, category=category, level=lv, tonnage=tn, administration=administration,
                    exam_codes=dump_codes(exam_codes) if administration == 'US' and category == 'deck' else None,
                    questions_json=json.dumps(questions, ensure_ascii=False),
                    question_count=len(questions), is_demo=False,
                    questions_at_upload=len(questions),
                    images_at_upload=len({qid for qid, _ in images}) if images else 0)   # колко снимки трябва да са записани
        db.session.add(test)
        tests.append(test)
    db.session.flush()
    ids = [t.id for t in tests]
    db.session.commit()
    created = []
    failed = []     # въпроси, чиято снимка не е записана (първото ниво; копията повтарят същите снимки)
    for i, (tid, lv) in enumerate(zip(ids, levels)):
        if not images:
            saved = 0
        elif i == 0:
            saved = save_test_images(tid, images, failed)       # качва се само веднъж
        else:
            saved = copy_test_images(ids[0], tid)               # останалите нива — копие на вече качените
        created.append({'id': tid, 'level': lv, 'tonnage': combos[i][1], 'images_saved': saved, 'images_failed': sorted(set(failed))})
    return created


def uses_exam_codes(administration, category):
    """Only a US Deck test is placed under USCG exams (services/us_deck.py); every other test has none."""
    return administration == 'US' and category == 'deck'


def chosen_exam_codes(administration, category, raw):
    """(codes, error) from the exams chosen in the upload popup / edit page: a US Deck test needs at least one exam, nothing else has any."""
    if not uses_exam_codes(administration, category):
        return None, None
    codes = clean_codes(raw)
    if codes is None:
        return None, 'Unknown exam code'
    if not codes:
        return None, 'Choose where the test appears (at least one USCG exam)'
    return codes, None


@admin_tests_mgmt.route('/tests/force-upload', methods=['POST'])
@admin_required
def force_upload():
    """Качва тест използвайки вече парснатите данни от сесията"""
    pending_file = session.get('pending_upload_file')
    if pending_file and __import__('os').path.exists(pending_file):
        with open(pending_file) as _pf:
            pending = __import__('json').load(_pf)
    else:
        pending = session.get('pending_upload')
    if not pending:
        return jsonify({'error': 'No data to upload'}), 400
    
    new_title = request.json.get('title', pending['title'])
    
    images_to_save = [
        (qid, (base64.b64decode(b64data), fmt))
        for qid, b64data, fmt in pending.get('images_b64', [])
    ]
    questions = json.loads(pending['questions_json'])
    created = create_tests_for_levels(new_title, pending['category'], pending['level'],
                                      questions, images_to_save, pending['tonnage'], pending['administration'], pending.get('exam_codes'))
    session.pop('pending_upload', None)
    return jsonify({'success': True, 'title': new_title, 'total': pending['question_count'],
                    'tests_created': len(created), 'levels': [c['level'] for c in created],
                    'images_expected': len(images_to_save) * len(created),
                    'images_saved': sum(c['images_saved'] for c in created),
                    'images_failed': created[0]['images_failed'],
                    'images_unreadable': pending.get('images_unreadable', 0),
                    **saved_notes(pending)})

# toggle_demo route removed - use /admin/demo/toggle/<id>

@admin_tests_mgmt.route('/tests/preview', methods=['POST'])
@admin_required
def preview_upload():
    """Брой въпроси и снимки в избрания файл — преди да се качи (нищо не се записва)."""
    from app.services.upload_preview import count_import
    file = request.files.get('file')
    if not file:
        return jsonify({'error': 'No file'}), 400
    suffix = upload_suffix(file)
    if suffix not in UPLOAD_SUFFIXES:
        return jsonify({'error': 'Only .xls, .xlsx and .pdf files are supported'}), 400
    fd, filepath = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    try:
        file.save(filepath)
        from app.services.sheet_import import scan_sheets, totals
        sheets = scan_sheets(filepath, parse_xls_colors, count_import)
        return jsonify({'success': True, **totals(sheets), 'sheets': sheets})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        try: os.remove(filepath)
        except OSError: pass


def upload_sheets(filepath, sheets, title, category, level, tonnage, administration, exam_codes=None):
    """Няколко листа от един файл -> по един тест на лист ('<заглавие> - <лист>'; заето заглавие получава (n))."""
    from app.services.test_import_images import collect_images, unreadable_pictures
    from app.services.sheet_import import sheet_names, sheet_title, free_title
    names = sheet_names(filepath)
    tests, skipped = [], []
    try:
        for i in sheets:
            if not 0 <= i < len(names):
                return jsonify({'error': f'Sheet {i} does not exist'}), 400
            questions = parse_xls_colors(filepath, i)
            if not len(questions):
                skipped.append(names[i])
                continue
            images = collect_images(questions)
            final = free_title(sheet_title(title, names[i], True), lambda t: Test.query.filter_by(title=t).first() is not None)
            created = create_tests_for_levels(final, category, level, questions, images, tonnage, administration, exam_codes)
            tests.append({'title': final, 'sheet': names[i], 'total': len(questions),
                          'images_expected': len(images) * len(created),
                          'images_saved': sum(c['images_saved'] for c in created),
                          'images_failed': created[0]['images_failed'],
                          'images_unreadable': unreadable_pictures(questions) or 0,
                          **import_notes(questions),
                          'tests_created': len(created), 'levels': [c['level'] for c in created]})
    finally:
        try: os.remove(filepath)
        except OSError: pass
    return jsonify({'success': True, 'tests': tests, 'skipped': skipped,
                    'total': sum(t['total'] for t in tests), 'tests_created': sum(t['tests_created'] for t in tests),
                    'title': ', '.join(t['title'] for t in tests)})


@admin_tests_mgmt.route('/tests/upload', methods=['POST'])
@admin_required
def upload_test():
    file = request.files.get('file')
    title = request.form.get('title', '').strip()
    category = request.form.get('category', 'deck')
    level = request.form.get('level', 'Operational Level')
    tonnage = request.form.get('tonnage')
    administration = request.form.get('administration')

    if not file:
        return jsonify({'error': 'No file'}), 400
    if not is_valid_administration(administration):
        return jsonify({'error': 'Choose the administration of the test'}), 400
    if not has_tonnage(administration):
        tonnage = None                                  # the administration has no tonnage (US): one test per level, tonnage stays empty
    elif not is_valid_tonnage(tonnage):
        return jsonify({'error': 'Choose the vessel tonnage (500 GT or more / Up to 500 GT / both)'}), 400
    if invalid_levels(level):
        return jsonify({'error': f'Unknown level: {level}'}), 400
    exam_codes, exam_error = chosen_exam_codes(administration, category, request.form.get('exam_codes'))
    if exam_error:
        return jsonify({'error': exam_error}), 400

    suffix = upload_suffix(file)
    if suffix not in UPLOAD_SUFFIXES:
        return jsonify({'error': 'Only .xls, .xlsx and .pdf files are supported'}), 400
    filename = os.path.basename(file.filename)                 # заглавието по подразбиране — от истинското име (и на кирилица)
    fd, filepath = tempfile.mkstemp(suffix=suffix)             # разширението се пази и когато secure_filename изхвърли името
    os.close(fd)
    file.save(filepath)

    try:
        try:
            sheets = [int(i) for i in json.loads(request.form.get('sheets') or '[]')]
        except (ValueError, TypeError):
            return jsonify({'error': 'Invalid sheet list'}), 400
        if sheets:
            from app.services.sheet_import import sheet_names
            if len(sheet_names(filepath)) > 1:
                return upload_sheets(filepath, sheets, title or os.path.splitext(filename)[0],
                                     category, level, tonnage, administration, exam_codes)
        print(f"UPLOAD: Starting parse of {filename}, size={os.path.getsize(filepath)} bytes")
        questions = parse_xls_colors(filepath, sheets[0] if sheets else None)
        print(f"UPLOAD: Parsed {len(questions)} questions")
        with_img = sum(1 for q in questions if q.get('has_image'))
        print(f"UPLOAD: Questions with images: {with_img}")
        final_title = title if title else os.path.splitext(filename)[0]
        
        # Снимките (на въпроси и на отговори) се изваждат от въпросите ПРЕДИ да се запише JSON
        from app.services.test_import_images import collect_images
        images_to_save = collect_images(questions)
        from app.services.test_import_images import unreadable_pictures
        unreadable = unreadable_pictures(questions) or 0       # снимки във файла, които не са прикачени към въпрос/отговор

        # Провери за дублиращо се заглавие
        existing = Test.query.filter_by(title=final_title).first()
        if existing:
            force = request.form.get('force', 'false')
            if force != 'true':
                # Запази парснатите данни в сесията за по-късно
                import pickle, base64
                # Запазваме в /tmp вместо в сесията (cookie limit)
                _pending_data = {
                    'questions_json': __import__('json').dumps(
                        questions,
                        ensure_ascii=False
                    ),
                    'question_count': len(questions),
                    'category': category,
                    'level': level,
                    'tonnage': tonnage,
                    'administration': administration,
                    'exam_codes': exam_codes,
                    'title': final_title,
                    'images': images_to_save,
                    'images_unreadable': unreadable,
                    **import_notes(questions)
                }
                _pending_file = f'/tmp/pending_upload_{session.get("user_id","admin")}.json'
                with open(_pending_file, 'w') as _pf:
                    # ВАЖНО: images СА включени тук (base64), не изключени —
                    # преди тази поправка се губеха мълчаливо при force upload
                    # на тест със същото заглавие (никога не стигаха до
                    # save_test_images(), нямаше никаква грешка в логовете).
                    _pending_images_b64 = [
                        [qid, base64.b64encode(img_bytes).decode('ascii'), fmt]
                        for qid, (img_bytes, fmt) in _pending_data['images']
                    ]
                    __import__('json').dump({
                        **{k: v for k, v in _pending_data.items() if k != 'images'},
                        'images_b64': _pending_images_b64,
                    }, _pf)
                session['pending_upload_file'] = _pending_file
                session['pending_upload'] = {
                    'title': final_title,
                    'category': category,
                    'level': level,
                    'tonnage': tonnage,
                    'administration': administration,
                    'exam_codes': exam_codes,
                    'question_count': len(questions)
                }
                os.remove(filepath)
                return jsonify({'duplicate': True, 'title': final_title})
            else:
                # Намери следващия свободен индекс
                idx = 1
                while Test.query.filter_by(title=f"{final_title} ({idx})").first():
                    idx += 1
                final_title = f"{final_title} ({idx})" 

        created = create_tests_for_levels(final_title, category, level, questions, images_to_save, tonnage, administration, exam_codes)
        os.remove(filepath)
        images_saved = sum(c['images_saved'] for c in created)

        return jsonify({'success': True, 'total': len(questions), 'title': final_title,
                        'images_expected': len(images_to_save) * len(created),
                        'images_saved': images_saved, 'images_failed': created[0]['images_failed'],
                        'images_unreadable': unreadable, **import_notes(questions), 'tests_created': len(created),
                        'levels': [c['level'] for c in created]})
    except Exception as e:
        try: os.remove(filepath)
        except: pass
        return jsonify({'error': str(e)}), 500

@admin_tests_mgmt.route('/tests/<int:test_id>/edit')
@admin_required
def edit_test(test_id):
    test = Test.query.get_or_404(test_id)
    questions = test.get_questions()
    questions = inject_images(test_id, questions)
    return render_template('admin/edit_test.html', test=test, questions=questions, tonnages=TONNAGE_CHOICES,
                           us_areas=US_AREAS, us_area_labels=US_AREA_LABELS, exam_codes=load_codes(test.exam_codes))

@admin_tests_mgmt.route('/tests/<int:test_id>/update-info', methods=['POST'])
@admin_required
def update_test_info(test_id):
    test = Test.query.get_or_404(test_id)
    data = request.json
    if 'level' in data and invalid_levels(data['level']):
        return jsonify({'error': f"Unknown level: {data['level']}"}), 400
    uses_tonnage = has_tonnage(test.administration)
    if uses_tonnage and 'tonnage' in data and not is_valid_tonnage(data['tonnage']):
        return jsonify({'error': 'Invalid tonnage'}), 400
    codes = None
    if 'exam_codes' in data:
        codes, exam_error = chosen_exam_codes(test.administration, test.category, json.dumps(data['exam_codes']))
        if exam_error:
            return jsonify({'error': exam_error}), 400
    if codes is not None:                      # the level copies of one test (same title) are placed together
        for sibling in Test.query.filter_by(title=test.title, administration=test.administration, category=test.category).all():
            sibling.exam_codes = dump_codes(codes)
    test.title = data.get('title', test.title)
    db.session.commit()
    created = apply_level_choice(test, data.get('level', test.level), data.get('tonnage', test.tonnage) if uses_tonnage else test.tonnage)
    return jsonify({'success': True, 'level': test.level, 'created_levels': created})

@admin_tests_mgmt.route('/tests/<int:test_id>/delete', methods=['POST'])
@admin_required
def delete_test(test_id):
    test = Test.query.get_or_404(test_id)
    try:
        delete_test_completely(test)
    except Exception as e:
        current_app.logger.exception('Delete test %s failed', test_id)
        return jsonify({'success': False, 'error': 'The test could not be deleted. Nothing was removed.'}), 500
    return jsonify({'success': True})

@admin_tests_mgmt.route('/tests/<int:test_id>/questions')
@admin_required
def get_test_questions(test_id):
    test = Test.query.get_or_404(test_id)
    return jsonify({'questions': test.get_questions(), 'title': test.title})

@admin_tests_mgmt.route('/tests/<int:test_id>/questions', methods=['POST'])
@admin_required
def save_test_questions(test_id):
    try:
        test = Test.query.get_or_404(test_id)
        questions = request.json.get('questions', [])

        # Запази has_image флага от оригиналните въпроси
        original = {str(q['id']): q for q in test.get_questions()}
        
        for q in questions:
            # Възстанови has_image от оригинала
            orig = original.get(str(q['id']))
            if orig and orig.get('has_image'):
                q['has_image'] = True
            if orig and orig.get('tag'):
                q['tag'] = orig['tag']                     # етикетът на режима не е в редактора - остава

            # Разминаването с колоната на файла остава върху въпроса само докато админът не го потвърди в Edit
            if q.pop('conflict', False) and (orig or {}).get('conflict'):
                q['conflict'] = orig['conflict']

            # Възстанови has_image на отговорите (формата на редактора не го носи)
            orig_opts = (orig or {}).get('options') or []
            for o_idx, opt in enumerate(q.get('options', [])):
                if o_idx < len(orig_opts) and isinstance(orig_opts[o_idx], dict) and orig_opts[o_idx].get('has_image'):
                    opt['has_image'] = True

            # Гарантира само ЕДИН верен отговор
            correct_found = False
            for opt in q.get('options', []):
                if opt.get('isCorrect') and not correct_found:
                    correct_found = True
                elif opt.get('isCorrect') and correct_found:
                    opt['isCorrect'] = False
            # без верен отговор остава без верен (не се налучква): въпросът чака админа и не се дава на потребителите

        test.questions_json = json.dumps(questions, ensure_ascii=False)
        test.question_count = len(questions)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        import traceback
        print("SAVE QUESTIONS ERROR:", traceback.format_exc())
        return jsonify({'error': str(e)}), 500
