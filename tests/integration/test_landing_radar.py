"""Landing: радар фон + статичен изглед от дашборда между „How it works“ и плановете."""
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]


@pytest.fixture
def html(client):
    res = client.get('/')
    assert res.status_code == 200
    return res.get_data(as_text=True)


def test_radar_section_sits_between_how_it_works_and_plans(html):
    how, radar, plans = html.index('id="how"'), html.index('id="radar"'), html.index('id="plans"')
    assert how < radar < plans


def test_preview_is_decorative_inert_and_not_interactive(html):
    block = html.split('id="radar"')[1].split('id="plans"')[0]
    assert 'data-radar' in block and 'aria-hidden="true" inert' in block
    for bad in (' onclick=', ' href=', '<script', '<style', '<form', '<input', '<button'):
        assert bad not in block, bad
    for text in ('Tests Completed', 'Available Tests', 'Last Results', 'Home', 'All Mistakes', 'Notifications'):
        assert text in block


def test_assets_are_loaded_and_exist(html):
    for asset in ('css/dashboard.css', 'css/dashboard-mobile.css', 'css/user-layout.css', 'css/landing-radar.css', 'js/radar-bg.js'):
        assert asset in html
        assert (ROOT / 'app/static' / asset).exists()


@pytest.mark.skipif(shutil.which('node') is None, reason='node не е наличен')
def test_radar_script_is_valid_js_and_respects_motion_and_visibility():
    js = ROOT / 'app/static/js/radar-bg.js'
    subprocess.run(['node', '--check', str(js)], check=True)
    src = js.read_text(encoding='utf-8')
    assert 'prefers-reduced-motion' in src and 'IntersectionObserver' in src and 'visibilitychange' in src
