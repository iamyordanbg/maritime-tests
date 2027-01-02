"""Шрифтът на страниците за влезли потребители е с 2px по-голям (css/app-text.css) - за всеки Tailwind размер, който те ползват."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'app'


def test_every_size_of_the_pages_has_a_line():
    css = (ROOT / 'static/css/app-text.css').read_text(encoding='utf-8')
    files = [f for f in (ROOT / 'templates/user').glob('*.html')] + [ROOT / 'templates/layouts' / n for n in ('user_sidebar.html', '_mobile_nav.html', '_mobile_header.html', '_page_header.html')]
    files += [f for f in (ROOT / 'static/js').glob('*.js') if 'admin' not in f.name]
    used = {n for f in files for n in re.findall(r'(?<![\w-])text-\[([\d.]+)px\]', f.read_text(encoding='utf-8'))}
    output = (ROOT / 'static/css/output.css').read_text(encoding='utf-8')
    used = {n for n in used if '.text-\\[' + n.replace('.', '\\.') + 'px\\]' in output}          # the others do nothing (precompiled Tailwind)
    assert used
    for n in used:
        rule = '.text-\\[' + n.replace('.', '\\.') + 'px\\] { font-size: ' + f'{float(n) + 2:g}px; }}'
        assert rule in css, n


def test_all_user_pages_load_it():
    for f in (ROOT / 'templates/user').glob('*.html'):
        html = f.read_text(encoding='utf-8')
        if 'layouts/base.html' in html.split('\n', 1)[0]:
            assert 'css/app-text.css' in html, f.name
