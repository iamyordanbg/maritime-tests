"""Демо: бадж „N demo“ на Deck/Engine Ratings се рисува при показване на отдела, не само при отваряне на картата."""
import os, re

JS = open(os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'static', 'js', 'demo.js'), encoding='utf-8').read()


def _body(name):
    m = re.search(r'function %s\(\)\{.*?\n\}\n' % name, JS, re.S)
    return m.group(0)


def test_rank_renderers_also_render_the_ratings_badge():
    assert "renderRatings('deck')" in _body('renderDeckRanks')
    assert "renderRatings('engine')" in _body('renderEngineRanks')
