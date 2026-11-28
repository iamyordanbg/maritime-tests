"""App pages must not zoom on phones (viewport locked, double-tap zoom off)."""
import pathlib


def test_viewport_locked(client):
    html = client.get('/').get_data(as_text=True)
    assert 'maximum-scale=1.0' in html and 'user-scalable=no' in html


def test_touch_action_and_gesture_block():
    root = pathlib.Path(__file__).resolve().parents[2] / 'app/static'
    assert 'touch-action: manipulation' in (root / 'css/user-layout.css').read_text()
    assert 'gesturestart' in (root / 'js/base.js').read_text()
