"""Снимките към въпроси: по-голяма снимка в теста и голям прозорец (цял екран на телефон) при отваряне - без ново копие на кода."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'app'
CSS = (ROOT / 'static' / 'css' / 'image-lightbox.css').read_text()
JS = (ROOT / 'static' / 'js' / 'image-lightbox.js').read_text()


def test_question_image_box_keeps_the_original_sizes():
    assert 'width: calc(180px * var(--q-img-scale, 0.7))' in CSS          # phones
    assert 'width: calc(300px * var(--q-img-scale, 0.7))' in CSS          # laptops
    assert 'width: calc(360px * var(--q-img-scale, 0.7))' in CSS          # large monitors
    assert 'data-admin' not in CSS                                         # no per-administration sizes in this environment


def test_lightbox_is_a_large_window_on_desktop_and_a_picture_sized_frame_on_phones():
    assert 'vw * 0.9' in JS and 'vh * 0.86' in JS and 'MAX_UPSCALE = 3' in JS      # desktop: up to ~90% x ~86% of the screen
    assert 'isPhone()' in JS and 'PHONE_MAX = 767' in JS and 'PHONE_MAX_H = 0.45' in JS
    assert 'st.vw = isPhone() ? st.bw' in JS and 'st.vh = isPhone() ? st.bh' in JS       # phone: the frame is exactly the picture
    assert '@media (max-width: 767px)' in CSS and 'touch-action: none' in CSS
    assert 'function phoneViewSize' in JS and 'top: 0; left: 50%' not in CSS            # the phone frame is centred and grows with the picture
    assert '100dvh' not in CSS and 'width: 100vw' not in CSS                          # no longer the whole window
    assert 'ZOOM' not in JS and 'thumb' not in JS                          # the old "2x the thumbnail" limit is gone
