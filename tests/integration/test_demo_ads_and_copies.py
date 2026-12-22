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
    for sel in ('#simContent[data-theme="light"] #adInterstitial', '#simContent[data-theme="white"] #adInterstitial',
                '#simContent[data-theme="ink"] #adInterstitial', '#simContent[data-theme="dark"] #adInterstitial',
                '#mainContent[data-theme="white"] .ad-slot'):
        assert sel in css
    assert '#ffffff' in css                                # the same colour as #qBox in the White theme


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


def read(path):
    from pathlib import Path
    return (Path(__file__).resolve().parents[2] / path).read_text(encoding='utf-8')


def test_demo_popup_counter_counts_each_shown_popup_and_starts_at_zero(client):
    from app.services.stats import get_admin_stats
    assert get_admin_stats()['demo_sessions'] == 0
    client.get('/demo')                                           # opening the demo page is not counted any more
    assert get_admin_stats()['demo_sessions'] == 0
    assert client.post('/demo/limit-reached').status_code == 204
    assert client.post('/demo/limit-reached').status_code == 204
    assert get_admin_stats()['demo_sessions'] == 2
    assert "fetch('/demo/limit-reached'" in read('app/static/js/demo-limit-popup.js')


def test_passive_promos_count_only_plans_that_ended_after_the_zeroing_moment(app):
    from datetime import timedelta
    from app.extensions import db
    from app.models.user import User
    from app.services.stats import get_admin_stats, STATS_COUNT_FROM
    from werkzeug.security import generate_password_hash
    assert get_admin_stats()['used_promos'] == 0
    for i, ended in enumerate((STATS_COUNT_FROM - timedelta(days=30), STATS_COUNT_FROM + timedelta(minutes=1))):
        db.session.add(User(name=f'p{i}', email=f'p{i}@test.bg', password=generate_password_hash('x'), plan='plus', plan_expires_at=ended))
    db.session.commit()
    try:
        assert get_admin_stats()['used_promos'] == 1
    finally:
        User.query.filter(User.email.in_(['p0@test.bg', 'p1@test.bg'])).delete(synchronize_session=False)
        db.session.commit()


def test_simulator_upgrade_card_takes_the_question_place_but_is_not_a_step():
    js = read('app/static/js/simulator.js')
    html = read('app/templates/user/simulator.html')
    assert 'adSlotIndices' not in js and 'shouldShowAd' not in js and 'AD_EVERY_ANSWERS = 10' in js      # after every 10th ANSWER, not by position
    assert 'questions.map(q => q.id)' in js      # the ad is not a step: it never counts as a question
    assert 'upgrade-ad.js' in html and 'dismissAdInterstitial' not in js + html      # no button of its own: Back / Continue below go on
    assert 'dn-secondary-btn' not in html


def test_promo_all_counts_only_codes_created_after_the_zeroing_moment(app):
    from datetime import timedelta
    from app.extensions import db
    from app.models.promo import PromoCode
    from app.services.stats import get_admin_stats, STATS_COUNT_FROM
    before = get_admin_stats()['promo_all']
    db.session.add_all([PromoCode(code='OLD-ZERO-1', access_type='Regular tests', created_at=STATS_COUNT_FROM - timedelta(days=5)),
                        PromoCode(code='NEW-ZERO-1', access_type='Regular tests', created_at=STATS_COUNT_FROM + timedelta(minutes=1))])
    db.session.commit()
    try:
        assert get_admin_stats()['promo_all'] == before + 1
    finally:
        PromoCode.query.filter(PromoCode.code.in_(['OLD-ZERO-1', 'NEW-ZERO-1'])).delete(synchronize_session=False)
        db.session.commit()


def test_upgrade_card_data_comes_from_plans_py_and_pages_load_it(db, demo_test, client, free_user):
    from app.services.plans import PLANS
    from app.services.upgrade_ads import upgrade_ad_plans
    plans = {p['key']: p for p in upgrade_ad_plans()}
    assert set(plans) == {'basic', 'plus', 'gold'}
    assert plans['plus']['price'] == PLANS['plus']['price'] and plans['gold']['tests'] == PLANS['gold']['tests_quota']
    assert plans['gold']['codes'] == PLANS['gold']['promo_codes']
    js = read('app/static/js/upgrade-ad.js')
    assert "cta.target = '_blank'" in js and "link.target = '_blank'" in js and 'location.href' not in js      # CLAUDE.md rule 13: the test is never lost
    assert 'UPGRADE_WEIGHTS = { overview: 1, basic: 1, plus: 3 }' in js and 'Gold only inside the overview' in js
    assert 'onclick' not in js and 'innerHTML' not in js                    # built with DOM calls: ad text from the admin cannot inject markup
    for tpl in ('app/templates/user/test.html', 'app/templates/user/simulator.html'):
        html = read(tpl)
        assert 'js/upgrade-ad.js' in html and 'css/upgrade-ad.css' in html and 'upgrade_ad_plans()|tojson' in html and 'is_free_plan' in html
