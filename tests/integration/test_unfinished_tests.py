"""Незавършен тест: прозорецът „Продължи / Започни отначало“, редът на Начало."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'app'


def _read(path):
    return (ROOT / path).read_text(encoding='utf-8')


def test_window_and_script_are_on_both_solving_pages_but_not_in_the_demo():
    for page in ('test', 'simulator'):
        assert "{% if not is_demo %}{% include 'user/_resume_modal.html' %}{% endif %}" in _read(f'templates/user/{page}.html')
    modal = _read('templates/user/_resume_modal.html')
    assert 'auth-panel narrow center' in modal and 'js/test-progress.js' in modal


def test_home_has_the_row():
    html = _read('templates/user/dashboard.html')
    assert 'id="unfinishedTests" hidden' in html and 'js/unfinished-tests.js' in html
