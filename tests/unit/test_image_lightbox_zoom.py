"""Question-image viewer: zoom with wheel / pinch (no zoom buttons), move by dragging, never lose the picture, close by tap / click on the picture or the X."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'app'
JS_PATH = ROOT / 'static' / 'js' / 'image-lightbox.js'
JS = JS_PATH.read_text()
HTML = (ROOT / 'templates' / 'layouts' / '_image_lightbox.html').read_text()
CSS = (ROOT / 'static' / 'css' / 'image-lightbox.css').read_text()


def test_viewer_supports_every_way_of_zooming():
    for token in ("'wheel'", 'pointerdown', 'setPointerCapture', "mode: 'pinch'", "'ArrowLeft'", "k === '+'", 'ctrlKey'):
        assert token in JS, token
    assert 'MAX_SCALE = 4' in JS             # enlargement is capped (no endless zoom)
    assert 'DOUBLE_MS' not in JS and 'TAP_SCALE' not in JS      # a tap closes the viewer: no double-tap zoom
    assert 'function clamp' in JS            # the picture can never be dragged out of sight


def test_viewer_markup_has_only_the_close_button():
    assert 'data-zoom' not in HTML and 'img-lightbox-btn' not in HTML          # no + / - / fit buttons anywhere
    assert 'img-lightbox-close' in HTML and "_('Close image')" in HTML
    assert 'tapped = true' in JS.split('function onUp')[1].split('function onWheel')[0]                  # a plain tap / click closes ...
    assert "v.addEventListener('click'" in JS and 'window.closeImgModal(); } });' in JS                  # ... on the click (no ghost click on the picture below)


def test_view_stops_the_browser_from_scrolling_or_zooming_the_page():
    assert 'touch-action: none' in CSS and 'overscroll-behavior: contain' in CSS
    assert 'min-width: 40px' in CSS or 'width: 40px; height: 40px' in CSS      # tap targets >= 36px


def test_viewer_script_is_valid_javascript():
    r = subprocess.run(['node', '--check', str(JS_PATH)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr

