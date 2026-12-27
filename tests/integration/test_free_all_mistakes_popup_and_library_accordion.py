"""All Mistakes on an account without the feature opens the shared popup (no inline card); the library ranks grow to their real content height."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AJAX = {'X-Requested-With': 'XMLHttpRequest'}


def test_free_user_gets_the_shared_popup_not_the_inline_card(client, free_user):
    client.post('/login', data={'email': 'free@test.bg', 'password': 'Test123'}, headers=AJAX)
    html = client.get('/all-mistakes').get_data(as_text=True)
    box = html.split('id="amNotActiveModal"')[1].split('id="amLockedModal"')[0]
    assert 'auth-panel narrow center' in html and 'dn-icon' not in box
    assert 'Not active on this plan' in box and 'View plans' in box
    assert 'auth-subtitle' not in box                      # only the title and the button
    assert 'data-plans="/billing/plans"' in box            # the button leads to the plans page
    assert 'class="am-empty"' not in html


def test_popup_script_and_css_are_shared_files():
    js = (ROOT / 'app/static/js/all-mistakes.js').read_text(encoding='utf-8')
    assert 'amNotActiveModal' in js and 'style.display' in js
    css = (ROOT / 'app/static/css/all-mistakes.css').read_text(encoding='utf-8')
    assert '#amNotActiveModal .auth-panel' in css and '#amNotActiveModal .auth-close-btn' in css


def test_library_rank_panel_has_no_fixed_height_limit():
    css = (ROOT / 'app/static/css/library.css').read_text(encoding='utf-8')
    assert 'max-height: 1000px' not in css
    assert 'grid-template-rows: 0fr' in css and 'grid-template-rows: 1fr' in css


def test_library_rank_panel_column_can_shrink_so_long_titles_do_not_widen_it():
    css = (ROOT / 'app/static/css/library.css').read_text(encoding='utf-8')
    body = [l for l in css.splitlines() if l.startswith('.rank-body {')][0]
    inner = [l for l in css.splitlines() if l.startswith('.rank-inner {')][0]
    assert 'grid-template-columns: minmax(0, 1fr)' in body
    assert 'min-width: 0' in inner
