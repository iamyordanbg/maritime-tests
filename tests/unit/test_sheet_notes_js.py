"""Известията от прегледа на файл с няколко листа са само за листа, към който се отнасят (admin_tests_notes.js)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[2] / 'app' / 'static' / 'js' / 'admin_tests_notes.js'
pytestmark = pytest.mark.skipif(shutil.which('node') is None, reason='node не е наличен')


def _notes(sheets_groups):
    """Пуска sheetNotes за всяка група листове в node и връща списъците с известия."""
    script = (JS.read_text(encoding='utf-8')
              + "\nfunction fewAnswersItem(n){return 'Question '+n.id+' ('+n.row+'): '+n.count+' of '+n.usual+' answers';}\n"
              + f"console.log(JSON.stringify({json.dumps(sheets_groups)}.map(g => sheetNotes(g))));")
    out = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


A = {'name': 'MPPSM', 'questions': 558, 'pictures_merged': 1, 'images_stored': 342}
B = {'name': 'K', 'questions': 345, 'questions_few_answers': 1,
     'few_answers': [{'id': 239, 'row': 241, 'count': 3, 'usual': 4}]}
C = {'name': 'OPT', 'questions': 128, 'questions_no_correct': 2, 'no_correct': [{'id': 5, 'row': 7}, {'id': 9, 'row': 11}]}


def test_each_sheet_gets_only_its_own_notes():
    a, b, c = _notes([[A], [B], [C]])
    assert len(a) == 1 and 'combined into one image' in a[0]['text'] and 'Question 239' not in a[0]['text']
    assert len(b) == 1 and b[0]['lines'] == ['Question 239 (241): 3 of 4 answers'] and b[0]['error']
    assert 'combined' not in b[0]['text'] and 'MPPSM' not in b[0]['text'] and 'K:' not in b[0]['text']      # няма имена на листове в известието
    assert len(c) == 1 and 'Question 5 (file row 7), Question 9 (file row 11)' in c[0]['text']


def test_a_clean_sheet_has_no_notes_and_single_sheet_keeps_all_notes_together():
    clean, together = _notes([[{'name': 'X', 'questions': 10}], [A, B, C]])
    assert clean == []
    assert len(together) == 3                                       # един лист/общ изглед: същите известия, събрани


def test_merged_pictures_notice_names_the_question_and_the_file_row():
    s = {'name': 'S', 'questions': 10, 'pictures_merged': 2, 'images_stored': 8,
         'merged_places': [{'id': 12, 'row': 345, 'where': 'question', 'count': 2}, {'id': 30, 'row': 402, 'where': 'b', 'count': 2}]}
    (note,) = _notes([[s]])[0]
    assert 'Question 12 (file row 345): the question, 2 pictures' in note['text']
    assert 'Question 30 (file row 402): answer b), 2 pictures' in note['text']
    assert 'number is the question number in the app' in note['text']


def test_conflict_between_marked_answer_and_correct_column_is_shown_per_sheet():
    d = {'name': 'PDF', 'questions': 585, 'questions_conflicts': 2,
         'conflicts': [{'id': 305, 'row': 309, 'marked': ['a'], 'column': 'b'}, {'id': 441, 'row': 445, 'marked': ['c'], 'column': 'a'}]}
    (notes,) = _notes([[d]])
    assert len(notes) == 1 and notes[0]['error']
    assert 'Question 305 (file row 309): marked a, column says b' in notes[0]['text']
    assert 'Question 441 (file row 445): marked c, column says a' in notes[0]['text']


def test_few_answers_are_listed_one_under_another():
    sheet = {'name': 'S', 'questions': 20, 'questions_few_answers': 3,
             'few_answers': [{'id': 5, 'row': 7, 'count': 2, 'usual': 4}, {'id': 9, 'row': 11, 'count': 3, 'usual': 4},
                             {'id': 12, 'row': 14, 'count': 3, 'usual': 4}]}
    (note,) = _notes([[sheet]])[0]
    assert note['lines'] == ['Question 5 (7): 2 of 4 answers', 'Question 9 (11): 3 of 4 answers', 'Question 12 (14): 3 of 4 answers']
    assert note['text'].startswith('3 questions have fewer answers than usual') and 'Question 5' not in note['text']


def test_few_answers_list_is_capped_and_counts_the_rest():
    many = [{'id': i, 'row': i + 2, 'count': 3, 'usual': 4} for i in range(1, 71)]
    (note,) = _notes([[{'name': 'S', 'questions': 70, 'questions_few_answers': 70, 'few_answers': many}]])[0]
    assert len(note['lines']) == 61 and note['lines'][-1] == '… and 10 more'
