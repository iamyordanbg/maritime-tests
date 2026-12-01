"""attach_pictures запомня къде няколко снимки са на едно място: номер на въпроса в приложението + ред във файла."""
import io

from PIL import Image

from app.services.test_import_images import ParsedQuestions, attach_pictures


def _png(color):
    b = io.BytesIO(); Image.new('RGB', (6, 6), color).save(b, 'PNG'); return b.getvalue()


def _questions():
    qs = ParsedQuestions()
    for i, row in enumerate((3, 7, 11)):
        qs.append({'id': i + 1, 'question': f'Q{i}', 'options': [{'text': c, '_ai': j} for j, c in enumerate('abcd')]})
    return qs, [3, 7, 11]


def test_places_with_several_pictures_are_listed_with_question_and_file_row():
    qs, rows = _questions()
    pics = [(8, 1, _png('red')), (9, 1, _png('blue')),          # два различни снимки на въпрос 2 (редове 8, 9)
            (11, 3, _png('green')), (11, 3, _png('black')),     # две на отговор в колона 3 (индекс 1 -> b) на въпрос 3
            (3, 1, _png('white'))]                              # една на въпрос 1 — не се записва
    stats = attach_pictures(qs, rows, pics, answer_cols=[2, 3, 4, 5])
    assert stats == {'question': 3, 'answer': 2}
    assert qs.merged_places == [{'id': 2, 'row': 7, 'where': 'question', 'count': 2},
                                {'id': 3, 'row': 11, 'where': 'b', 'count': 2}]


def test_no_merged_places_when_every_place_has_one_picture():
    qs, rows = _questions()
    attach_pictures(qs, rows, [(3, 1, _png('red')), (7, 1, _png('blue'))])
    assert qs.merged_places == []
