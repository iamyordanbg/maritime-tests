"""Question-image viewer: zoom far beyond the fitted size (wheel, pinch, double tap, buttons), move by dragging, never lose the picture."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'app'
JS_PATH = ROOT / 'static' / 'js' / 'image-lightbox.js'
JS = JS_PATH.read_text()
HTML = (ROOT / 'templates' / 'layouts' / '_image_lightbox.html').read_text()
CSS = (ROOT / 'static' / 'css' / 'image-lightbox.css').read_text()


def test_viewer_supports_every_way_of_zooming():
    for token in ("'wheel'", 'pointerdown', 'setPointerCapture', "mode: 'pinch'", 'DOUBLE_MS', "'ArrowLeft'", "k === '+'", 'ctrlKey'):
        assert token in JS, token
    assert 'MAX_SCALE = 10' in JS            # far beyond the fitted size
    assert 'function clamp' in JS            # the picture can never be dragged out of sight


def test_viewer_markup_has_zoom_buttons_with_translated_labels():
    for z in ('in', 'out', 'fit'):
        assert f'data-zoom="{z}"' in HTML
    from app.services.i18n_bg import BG
    for text in ('Zoom in', 'Zoom out', 'Fit to window', 'IMAGE (scroll to zoom, drag to move)', 'IMAGE (pinch to zoom, drag to move)'):
        assert text in BG, text
        assert "_('" + text + "')" in HTML, text


def test_view_stops_the_browser_from_scrolling_or_zooming_the_page():
    assert 'touch-action: none' in CSS and 'overscroll-behavior: contain' in CSS
    assert 'min-width: 40px' in CSS or 'width: 40px; height: 40px' in CSS      # tap targets >= 36px


def test_viewer_script_is_valid_javascript():
    r = subprocess.run(['node', '--check', str(JS_PATH)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr

