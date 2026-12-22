"""Review of a SIMULATOR result (/result/<id>) uses the new simulator design; Test / Mix reviews keep the old one."""
import json
from pathlib import Path

from app.models.result import TestResult
from tests.integration.test_option_images import _cleanup, _login_admin, _upload

ROOT = Path(__file__).resolve().parents[2]


def _review(db, admin_user, app, test_type):
    c = _login_admin(app, admin_user)
    _upload(c, 'RevSim')
    from app.models.test import Test
    t = Test.query.filter_by(title='RevSim').first()
    r = TestResult(user_id=admin_user.id, test_id=t.id, test_type=test_type, score=1, total=2, percent=50,
                   answers_json=json.dumps({'1': 0, '2': 0}), question_ids_json=json.dumps([1, 2]))
    db.session.add(r); db.session.commit()
    return c.get(f'/result/{r.id}').get_data(as_text=True)


def test_simulator_review_has_the_new_design_marks_and_letters(db, admin_user, app):
    try:
        html = _review(db, admin_user, app, 'simulator')
        assert 'rr-sim' in html and 'css/result-review-sim.css' in html
        assert html.count('class="rr-divider"') == 2 and 'class="rr-qnum"' in html
        assert 'class="rr-letter shrink-0">A<' in html and 'class="rr-letter shrink-0">D<' in html           # letters, not 1) 2)
        assert 'rr-mark-ok' in html and 'rr-mark-bad' in html and 'rr-notice' in html
        assert 'is-correct' in html and 'is-wrong' in html and 'rgba(16,185,129' in html and 'rgba(244,63,94' in html     # the green / red the review always used
    finally:
        _cleanup(db, 'RevSim')


def test_test_and_mix_reviews_keep_the_old_design(db, admin_user, app):
    for kind in ('test', 'mix'):
        try:
            html = _review(db, admin_user, app, kind)
            assert 'rr-sim' not in html and 'result-review-sim.css' not in html and 'rr-divider' not in html and 'rr-letter' not in html
            assert 'fa-circle-check' in html
        finally:
            _cleanup(db, 'RevSim')


def test_css_is_scoped_and_header_and_cards_share_the_rounding():
    css = (ROOT / 'app/static/css/result-review-sim.css').read_text(encoding='utf-8')
    for line in css.split('}'):
        sel = line.split('{')[0].strip()
        if sel and not sel.startswith(('/*', '@media')) and '/*' not in sel[:2]:
            assert '#mainContent.rr-sim' in sel or sel.startswith('}'), sel                  # nothing leaks to other pages
    assert 'border-radius: 16px' in css.split('[id^="qbox_"] {')[1].split('}')[0]
    assert 'border-radius: 16px' in css.split('> header.rr-hdr {')[1].split('}')[0]
    assert '--q-font-scale: 0.78' in css and '--a-font-scale: 0.72' in css


def test_reading_settings_font_sizes_are_scalable_on_the_review_page():
    js = (ROOT / 'app/static/js/reading-prefs.js').read_text(encoding='utf-8')
    assert 'calc(${qPx}px * var(--q-font-scale, 1)) !important; font-family: ${qFont} !important; font-weight: ${qWeight} !important; }\n        #mainContent .opt-label' in js
    assert '#mainContent .opt-label span:last-child { font-size: calc(${aPx}px * var(--a-font-scale, 1))' in js
