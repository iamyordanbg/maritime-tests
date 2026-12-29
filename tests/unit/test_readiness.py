"""The scale with the pass mark of the Windows program (services/readiness.py)."""
from types import SimpleNamespace as R

import pytest

from app.services.readiness import READY_RUNS, scale_of


def runs(*rows):
    return [R(percent=p, test_type=k) for p, k in rows]


@pytest.mark.parametrize('percent,level', [(0, 'low'), (69, 'low'), (70, 'mid'), (89, 'mid'), (90, 'ok'), (100, 'ok')])
def test_levels(percent, level):
    assert scale_of(runs((percent, 'test'))) == {'percent': percent, 'level': level}


def test_mistakes_do_not_count_and_only_the_last_five_on_home():
    # newest first, the results the rule was agreed on
    rows = runs((80, 'simulator'), (25, 'all_mistakes'), (75, 'all_mistakes_mix'), (80, 'simulator'), (80, 'simulator'), (80, 'simulator'), (80, 'simulator'),
                (80, 'test'), (100, 'simulator'), (60, 'simulator'), (20, 'test'), (40, 'test'), (70, 'test'), (80, 'test'))
    assert scale_of(rows, READY_RUNS) == {'percent': 80, 'level': 'mid'}
    assert scale_of(rows)['percent'] == 71
    assert scale_of(runs((25, 'mistakes'), (25, 'all_mistakes_wrong'))) is None and scale_of([]) is None
