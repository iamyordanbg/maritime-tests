"""No popup darkens or blurs the page behind it (decision of 30.12.2026): what covers the screen is transparent."""
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / 'app'
NOT_POPUPS = ('.demo-bg-shade', '.page-scene')          # backgrounds of a page, not of a popup
COVERS = re.compile(r'position: ?fixed')
ALL_SIDES = re.compile(r'inset: ?0|left: ?0; ?right: ?0; ?bottom: ?0')
DIMS = re.compile(r'(?<![\w-])background(-color)?: ?rgba\(|backdrop-filter:(?! ?none)')


def test_css_overlays_are_transparent():
    bad = []
    for f in (APP / 'static/css').glob('*.css'):
        if f.name == 'output.css':
            continue
        for selector, body in re.findall(r'([^{}]*)\{([^{}]*)\}', f.read_text(encoding='utf-8')):
            name = selector.split('*/')[-1].strip()
            overlay = (COVERS.search(body) and ALL_SIDES.search(body)) or re.search(r'(overlay|backdrop)$', name) and 'hero' not in name
            if overlay and DIMS.search(body) and not name.startswith(NOT_POPUPS):
                bad.append(f'{f.name}: {name}')
    assert not bad, bad


def test_templates_and_scripts_have_no_dimming_overlay():
    bad = []
    for f in [*(APP / 'templates').rglob('*.html'), *(APP / 'static/js').glob('*.js')]:
        for n, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
            for value in re.findall(r'''(?:class|style)="([^"]*)"|cssText = '([^']*)\'''', line):
                v = ''.join(value)
                tailwind = 'fixed' in v.split() and 'inset-0' in v and re.search(r'\bbg-\S+/\d+|backdrop-blur', v)
                if tailwind or (COVERS.search(v) and ALL_SIDES.search(v) and DIMS.search(v)):
                    bad.append(f'{f.name}:{n}')
    assert not bad, bad
