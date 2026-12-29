"""Фарът зад страниците: един и същ модул за сайта и програмата; на телефон в сайта го няма."""
from pathlib import Path


def test_scene_is_shared_and_phones_do_not_load_it():
    html = Path('app/templates/layouts/user_sidebar.html').read_text(encoding='utf-8')
    js = Path('app/static/js/lighthouse-scene.js').read_text(encoding='utf-8')
    css = Path('app/static/css/app-pages.css').read_text(encoding='utf-8')
    assert 'js/lighthouse-scene.js' in html and 'lighthouse-beam.css' in html
    assert "phone.matches && !window.IN_PROGRAM" in js
    assert '@media (max-width: 767px) { .page-scene { display: none; } }' in css
