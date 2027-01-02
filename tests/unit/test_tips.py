"""The small labels of objects (js/tips.js): one behaviour everywhere - with a mouse after a second, on a phone never on something that does an action."""
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / 'app'
JS = (APP / 'static/js/tips.js').read_text(encoding='utf-8')


def test_a_second_with_a_mouse_and_no_label_on_a_touched_action():
    assert 'DELAY_MS = 1000' in JS and 'setTimeout(() => show(target, title), DELAY_MS)' in JS
    assert "if (e.pointerType === 'touch' || !e.target.closest) return;" in JS          # a touch is not a hover
    assert 'target.matches(ACTION)) return;' in JS and 'timer = setTimeout(hide, TOUCH_MS);' in JS
    for action in ('button', 'label', '[data-on-click]'):
        assert action in re.search(r"ACTION = '(.*)';", JS).group(1)


def test_there_is_no_other_kind_of_label():
    own = [p.name for folder in ('static/js', 'static/css', 'templates') for p in (APP / folder).rglob('*')
           if p.suffix in ('.js', '.css', '.html') and p.name != 'output.css' and re.search(r'global-?tooltip|lock-tooltip', p.read_text(encoding='utf-8'), re.I)]
    assert own == []


def test_every_page_with_labels_loads_them():
    loaded = "static_url('js/tips.js')"
    for page in ('layouts/user_sidebar.html', 'layouts/admin_sidebar.html', 'user/test.html', 'user/simulator.html', 'user/result_review.html',
                 'user/all_mistakes_review.html', 'demo.html'):
        assert (APP / 'templates' / page).read_text(encoding='utf-8').count(loaded) == 1, page
