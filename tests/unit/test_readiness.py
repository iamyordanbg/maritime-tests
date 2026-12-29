"""The scale with the pass mark of the Windows program (services/readiness.py)."""
from types import SimpleNamespace as R

import pytest

from app.services.readiness import scale_of, scales_of


def runs(*rows):
    return [R(percent=p, test_type=k) for p, k in rows]


@pytest.mark.parametrize('percent,level', [(0, 'low'), (69, 'low'), (70, 'mid'), (89, 'mid'), (90, 'ok'), (100, 'ok')])
def test_levels(percent, level):
    assert scale_of(runs((percent, 'test')), 5) == {'percent': percent, 'level': level}


def test_mistakes_do_not_count_and_only_the_chosen_number():
    # newest first, the results the rule was agreed on
    rows = runs((80, 'simulator'), (25, 'all_mistakes'), (75, 'all_mistakes_mix'), (80, 'simulator'), (80, 'simulator'), (80, 'simulator'), (80, 'simulator'),
                (80, 'test'), (100, 'simulator'), (60, 'simulator'), (20, 'test'), (40, 'test'), (70, 'test'), (80, 'test'))
    assert [(c['runs'], c['scale']['percent']) for c in scales_of(rows)] == [(5, 80), (10, 70), (15, 71), (0, 71)]
    assert scale_of(runs((25, 'mistakes'), (25, 'all_mistakes_wrong')), 5) is None and all(c['scale'] is None for c in scales_of([]))
