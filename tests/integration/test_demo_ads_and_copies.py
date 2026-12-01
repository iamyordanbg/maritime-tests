"""Демо: без реклами в публичното демо; рекламите следват цвета на темата; копие на демо тест (друг тонаж/ниво) е демо."""
import re

from app.models.result import TestResult
from app.models.test import Test, TestImage
from tests.integration.test_option_images import _login_admin
from tests.integration.test_tonnage import _upload, _cleanup


def test_public_demo_runs_without_ads(db, demo_test, client):
    html = client.get(f'/demo/test/{demo_test.id}?mode=simulator').get_data(as_text=True)
    assert re.search(r'isFreePlanJs:\s*false', html)


def test_only_the_public_demo_lost_the_ads():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[2] / 'app/routes/test_taking.py').read_text(encoding='utf-8')
    assert 'DEMO_SHOWS_ADS = False' in src and 'is_free_plan=DEMO_SHOWS_ADS' in src
    assert "is_free_plan = not user.is_admin and not user.has_active_plan()" in src      # Free план в симулатора остава с реклами


def test_ad_cards_follow_the_reading_theme():
    from pathlib import Path
    css = (Path(__file__).resolve().parents[2] / 'app/static/css/ad-theme.css').read_text(encoding='utf-8')
    for sel in ('#simContent[data-theme="light"] #adInterstitial', '#simContent[data-theme="sepia"] #adInterstitial',
                '#simContent[data-theme="ink"] #adInterstitial', '#simContent[data-theme="dark"] #adInterstitial',
                '#mainContent[data-theme="sepia"] .ad-slot'):
        assert sel in css
    assert '#faf3e0' in css                                # същият цвят като #qBox в Sepia


def test_pages_load_the_ad_theme_css(db, basic_user, demo_test, client):
    html = client.get(f'/demo/test/{demo_test.id}?mode=simulator').get_data(as_text=True)
    assert 'css/ad-theme.css' in html


def test_copy_of_a_demo_test_is_demo_too(db, admin_user, app):
    c = _login_admin(app, admin_user)
    _upload(c, 'DemoCopy', tonnage='over_500')
    t = Test.query.filter_by(title='DemoCopy').one()
    c.post(f'/admin/demo/toggle/{t.id}')
    assert Test.query.get(t.id).is_demo
    c.post(f'/admin/tests/{t.id}/update-info', json={'title': 'DemoCopy', 'level': t.level, 'tonnage': 'both'})
    got = {x.tonnage: x.is_demo for x in Test.query.filter_by(title='DemoCopy').all()}
    assert got == {'over_500': True, 'up_to_500': True}
    _cleanup(db, 'DemoCopy')


def test_copy_of_a_normal_test_is_not_demo(db, admin_user, app):
    c = _login_admin(app, admin_user)
    _upload(c, 'NoDemoCopy', tonnage='over_500')
    t = Test.query.filter_by(title='NoDemoCopy').one()
    c.post(f'/admin/tests/{t.id}/update-info', json={'title': 'NoDemoCopy', 'level': t.level, 'tonnage': 'both'})
    assert [x.is_demo for x in Test.query.filter_by(title='NoDemoCopy').all()] == [False, False]
    _cleanup(db, 'NoDemoCopy')
