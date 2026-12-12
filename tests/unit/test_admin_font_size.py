"""Админ страниците (без страничното меню) ползват минимум 14px шрифт."""
import glob
import re

SMALL_CSS = re.compile(r'font-size:\s*(\d+)px')
SMALL_TW = re.compile(r'text-\[(\d+)px\]|\btext-xs\b')
ALLOWED_CSS = ('.ah-support-badge', 'width: 20px; height: 20px')   # значчета в кръгче, не текст


def test_admin_css_font_sizes_at_least_14px():
    for path in glob.glob('app/static/css/admin*.css'):
        if path.endswith('admin-sidebar.css'):
            continue
        for n, line in enumerate(open(path, encoding='utf-8'), 1):
            if any(a in line for a in ALLOWED_CSS):
                continue
            for m in SMALL_CSS.finditer(line):
                assert int(m.group(1)) >= 14 or int(m.group(1)) < 8, f'{path}:{n} {m.group(0)}'


def test_admin_templates_and_js_have_no_small_tailwind_text():
    for path in glob.glob('app/templates/admin/*.html') + glob.glob('app/static/js/admin*.js'):
        txt = open(path, encoding='utf-8').read()
        for m in SMALL_TW.finditer(txt):
            assert m.group(1) and int(m.group(1)) >= 14, f'{path}: {m.group(0)}'
