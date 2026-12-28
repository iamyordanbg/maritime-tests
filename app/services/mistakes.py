"""
app/services/mistakes.py
========================
"Mistakes" of a test: the questions answered wrongly in at least one of the last two Test / Mix runs.
"""
import json


def wrong_in(questions, results):
    """Set of question ids (str) answered wrongly in at least one of the results. Questions that are no longer in the test do not count."""
    by_id = {str(q['id']): q for q in questions}
    wrong = set()
    for result in results:
        for qid, index in json.loads(result.answers_json).items():
            q = by_id.get(str(qid))
            if not q:
                continue
            try:
                correct = q['options'][int(index)]['isCorrect']
            except (IndexError, KeyError):
                correct = False
            if not correct:
                wrong.add(str(qid))
    return wrong
