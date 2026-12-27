"""One shared image viewer: no page keeps its own copy of the lightbox/drag code."""
import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2] / 'app'


def test_pages_use_shared_lightbox():
    for t in ('user/test.html', 'user/simulator.html', 'user/result_review.html', 'admin/result_detail.html'):
        html = (ROOT / 'templates' / t).read_text()
        assert "layouts/_image_lightbox.html" in html and 'js/image-lightbox.js' in html, t
        assert 'id="imgModal"' not in html, t
    for j in ('test.js', 'simulator.js', 'admin_result_detail.js'):
        src = (ROOT / 'static/js' / j).read_text()
        assert 'function toggleLightbox' not in src and 'function dragStart' not in src, j
