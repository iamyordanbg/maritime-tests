"""Значката пред въпроса: подсказката е CSS (data-tip) със забавяне 0,5 сек, не браузърно title и без курсор-въпросче."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'app'


def test_question_tag_tooltip_is_a_delayed_css_tip_not_a_title_with_help_cursor():
    css = (ROOT / 'static' / 'css' / 'reading-theme.css').read_text()
    macro = (ROOT / 'templates' / 'layouts' / '_q_tag.html').read_text()
    common = (ROOT / 'static' / 'js' / 'common.js').read_text()
    assert 'cursor: help' not in css.split('.q-tag {')[1].split('}')[0]
    assert 'data-tip' in macro and 'title=' not in macro.split('macro')[1]
    assert "data-tip=" in common and ' title="' not in common.split('function qTextHtml')[1].split('}')[0]
    assert '0.5s' in css.split('.q-tag[data-tip]:hover::after')[1].split('}')[0]       # appears 0.5 s after hover / tap
