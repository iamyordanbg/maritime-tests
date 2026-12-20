"""Снимките към въпроси: по-голяма снимка в теста и голям прозорец (цял екран на телефон) при отваряне - без ново копие на кода."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'app'
CSS = (ROOT / 'static' / 'css' / 'image-lightbox.css').read_text()
JS = (ROOT / 'static' / 'js' / 'image-lightbox.js').read_text()


def test_question_image_box_is_large_enough_to_read_labels():
    assert 'width: calc(430px * var(--q-img-scale, 0.7))' in CSS          # phones: ~300px at the default scale
    assert 'width: calc(690px * var(--q-img-scale, 0.7))' in CSS          # laptops: ~480px
    assert 'width: calc(800px * var(--q-img-scale, 0.7))' in CSS          # large monitors: ~560px


def test_lightbox_is_a_large_window_on_desktop_and_the_whole_window_on_phones():
    assert 'vw * 0.9' in JS and 'vh * 0.86' in JS and 'MAX_UPSCALE = 3' in JS      # desktop: up to ~90% x ~86% of the screen
    assert 'isPhone()' in JS and 'PHONE_MAX = 767' in JS
    assert '@media (max-width: 767px)' in CSS and '100dvh' in CSS and 'width: 100vw' in CSS and 'touch-action: none' in CSS
    assert 'ZOOM' not in JS and 'thumb' not in JS                          # the old "2x the thumbnail" limit is gone


def test_lightbox_label_has_a_desktop_and_a_touch_text():
    html = (ROOT / 'templates' / 'layouts' / '_image_lightbox.html').read_text()
    assert 'img-lightbox-label-drag' in html and 'img-lightbox-label-touch' in html
    from app.services.i18n_bg import BG
    assert 'IMAGE (pinch to zoom, drag to move)' in BG and 'IMAGE (scroll to zoom, drag to move)' in BG
