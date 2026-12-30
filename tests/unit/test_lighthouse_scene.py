"""Фарът зад страниците: един и същ модул за сайта и програмата; на телефон стои неподвижен."""
from pathlib import Path


def test_scene_is_shared_and_stands_still_on_phones():
    html = Path('app/templates/layouts/user_sidebar.html').read_text(encoding='utf-8')
    js = Path('app/static/js/lighthouse-scene.js').read_text(encoding='utf-8')
    css = Path('app/static/css/app-pages.css').read_text(encoding='utf-8')
    assert 'js/lighthouse-scene.js' in html and 'lighthouse-beam.css' in html
    assert "if (!phone.matches || window.IN_PROGRAM) { turn(); return; }" in js          # phones do not load the beam
    assert '.page-scene .lamp-pivot { display: none; }' in css and '.page-scene { display: none; }' not in css
    assert 'lib-bg-image' not in Path('app/templates/user/library.html').read_text(encoding='utf-8')          # the Library has the same one
