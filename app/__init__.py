import os
from flask import Flask
from .extensions import db
from .routes import register_blueprints
from .models import User, Test, TestImage, DemoVisit, TestResult, PromoCode, MonthlySnapshot, Signal, Post, PostComment, FreeSession
from config import config
from werkzeug.security import generate_password_hash
from .services.db_migrations import migrate_db
from .services.bootstrap import create_admin, create_test_user

def create_app(config_name=None):
    if config_name is None:
        config_name = os.environ.get("FLASK_ENV", "production")

    app = Flask(__name__, 
                template_folder="templates",
                static_folder="static")
    app.config.from_object(config[config_name])
    if not app.config.get('TESTING') and not (app.config.get('RECAPTCHA_SITE_KEY') and app.config.get('RECAPTCHA_SECRET_KEY')):
        print("⚠ Turnstile keys not set - login/register bot protection is OFF")

    # Кара браузъра да пази снимките дълго локално, вместо да пита сървъра
    # "промениха ли се?" при всяко зареждане на страница — за тест с много
    # снимки, това означава реални мрежови "разговора" при ВСЯКО повторно
    # отваряне на СЪЩИЯ тест, дори снимките изобщо да не са се променили.
    # 30 дни е разумен баланс — снимките към въпроси не се сменят често.
    app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 60 * 60 * 24 * 30

    # Инициализираме extensions
    db.init_app(app)

    # ==== CACHE-BUSTING за JS/CSS static файлове ====
    # SEND_FILE_MAX_AGE_DEFAULT (30 дни) е нарочно дълъг за снимките (виж
    # коментара по-горе), но същото важи и за JS/CSS файлове по подразбиране
    # в Flask - при всяка поправка на JS бъг, браузърите на потребителите
    # продължават да сервират СТАРАТА кеширана версия до 30 дни, дори след
    # успешен redeploy (URL-ът никога не се сменя: /static/js/x.js винаги
    # същия адрес). static_url() добавя ?v=<mtime> query параметър, базиран
    # на реалното време на последна промяна на файла на диска - браузърът
    # вижда това като НОВ адрес при всяка промяна и презарежда файла, без да
    # губим дългото кеширане за файлове, които РЕАЛНО не са се променили.
    from flask import url_for as _url_for
    def static_url(filename):
        filepath = os.path.join(app.static_folder, filename)
        try:
            v = int(os.path.getmtime(filepath))
        except OSError:
            v = 0
        return f"{_url_for('static', filename=filename)}?v={v}"
    app.jinja_env.globals['static_url'] = static_url
    from app.services.registration_gate import is_paused, MAINTENANCE_TITLE, MAINTENANCE_TEXT
    from app.services.upgrade_ads import upgrade_ad_plans
    app.jinja_env.globals['upgrade_ad_plans'] = upgrade_ad_plans   # the paid plans offered by the free-plan upgrade card (services/upgrade_ads.py)
    app.jinja_env.globals['registrations_paused'] = is_paused   # temporary stop for new sign-ups (services/registration_gate.py)
    app.jinja_env.globals['maintenance_title'] = MAINTENANCE_TITLE
    app.jinja_env.globals['maintenance_text'] = MAINTENANCE_TEXT
    from app.services.review_persona import public_picture_url
    app.jinja_env.globals['review_picture'] = public_picture_url   # the photo shown with a review (admin list)

    from app.services.i18n import translate as _translate, current_lang as _current_lang
    app.jinja_env.globals['_'] = _translate                # {{ _('English text') }} -> the interface language (services/i18n.py)
    app.jinja_env.globals['ui_lang'] = _current_lang
    from app.services.i18n import js_texts as _js_texts
    from app.services.administration import ADMINISTRATIONS as _ADMINISTRATIONS, has_tonnage as _has_tonnage
    app.jinja_env.globals['administrations'] = _ADMINISTRATIONS
    app.jinja_env.globals['administration_has_tonnage'] = _has_tonnage   # False for US: no tonnage step / field
    from app.services.administration import has_areas as _has_areas
    app.jinja_env.globals['administration_has_areas'] = _has_areas       # True for US: Deck is split by navigation area
    from app.services.us_deck import positions_json as _us_deck_positions
    app.jinja_env.globals['us_deck_positions'] = _us_deck_positions       # JSON: the USCG deck positions of every navigation area (library + demo)
    from app.services.test_parts import splits_for as _splits_for
    app.jinja_env.globals['splits_for'] = _splits_for      # splits_for(test.question_count): (2, 3, 4, 5, 6), or () for a test too small to split into parts
    from app.services import library_admin as _library_admin
    app.jinja_env.globals['library_admins'] = _library_admin.available   # flags of the library / demo carousel
    app.jinja_env.globals['library_admin'] = _library_admin.current
    app.jinja_env.globals['library_admin_cookie'] = _library_admin.COOKIE_NAME
    app.jinja_env.globals['i18n_js'] = _js_texts           # window.I18N for static/js/i18n.js       # {{ ui_lang() }} -> 'en' / 'bg'

    # Регистрираме blueprints
    register_blueprints(app)

    # Context processors
    @app.context_processor
    def inject_greeting():
        from flask import session
        try:
            just_logged_in = session.pop("just_logged_in", False)
        except Exception:
            just_logged_in = False
        return dict(just_logged_in=just_logged_in)

    @app.context_processor
    def inject_admin_user():
        from flask import session
        admin_user = None
        try:
            if session.get("is_admin") and session.get("user_id"):
                admin_user = User.query.get(session["user_id"])
        except Exception:
            pass
        # `admin_user` may be overridden by an admin route (it passes the first admin); `session_admin` is always the one logged in
        return dict(admin_user=admin_user, session_admin=admin_user)

    @app.context_processor
    def inject_pending_reviews():
        # Само за админ сесия: брой отзиви в pending -> жълт индикатор на "Reviews"
        # в страничното меню (layouts/admin_sidebar.html). За останалите: 0, без заявка.
        from flask import session
        count = 0
        try:
            if session.get("is_admin"):
                from app.services.reviews import count_pending_reviews
                count = count_pending_reviews()
        except Exception:
            # Не скриваме грешката мълчаливо - индикаторът просто не се показва.
            app.logger.exception("pending reviews count failed")
        return dict(pending_reviews_count=count)

    @app.context_processor
    def inject_menu_switches():
        return dict(menu_news_conventions=app.config.get('MENU_NEWS_AND_CONVENTIONS', False),
                    dashboard_news_card=app.config.get('DASHBOARD_NEWS_CARD', False))

    @app.context_processor
    def inject_cf_beacon_token():
        return dict(cf_beacon_token=app.config.get('CF_BEACON_TOKEN', ''))

    @app.context_processor
    def inject_site_name():
        from app.services.site import SITE_NAME, SITE_SHORT_NAME
        return dict(site_name=SITE_NAME, site_short_name=SITE_SHORT_NAME)

    @app.context_processor
    def inject_device_policy():
        from app.services.session_guard import DEVICE_POLICY_NOTICE
        return dict(device_policy_notice=DEVICE_POLICY_NOTICE)

    @app.context_processor
    def inject_free_plan_days():
        from app.services.plans import FREE_PLAN      # single source of truth for the Free plan length (services/plans.py)
        return dict(free_plan_days=FREE_PLAN['days'])

    @app.context_processor
    def inject_turnstile():
        from app.services.turnstile import site_key
        return dict(turnstile_site_key=site_key())

    @app.context_processor
    def inject_seo():
        from app.services import seo
        return dict(seo_absolute=seo.absolute, seo_site_description=seo.site_description, seo_site_jsonld=seo.site_jsonld)

    @app.context_processor
    def inject_recaptcha():
        return dict(recaptcha_site_key=app.config.get("RECAPTCHA_SITE_KEY", ""))

    @app.before_request
    def _enforce_inactivity_timeout():
        """
        Automatic logout after N minutes of real inactivity. Background polls made by the open page itself do not
        renew the timer (see app/services/session_activity.py) but are still refused once the time is over.
        """
        from flask import session as _session, request as _request, jsonify as _jsonify, redirect as _redirect, url_for as _url_for
        from datetime import datetime as _dt
        from app.services.session_activity import counts_as_activity
        from app.services.session_guard import _wants_json
        if _request.path.startswith('/static'):
            return

        if 'user_id' in _session:
            now_ts = _dt.utcnow().timestamp()
            last = _session.get('last_activity')
            timeout_seconds = app.config['INACTIVITY_TIMEOUT_MINUTES'] * 60

            if last and (now_ts - last) > timeout_seconds:
                _session.clear()
                if _wants_json():
                    return _jsonify({'error': 'session_expired'}), 401
                return _redirect(_url_for('auth.login'))

            if counts_as_activity(_request.path, _request.args):
                _session['last_activity'] = now_ts

    from app.services.session_guard import enforce_single_session
    from app.services.device_signals import set_device_cookie
    app.after_request(set_device_cookie)          # 'did' cookie: id of this browser (admin security signals)
    app.before_request(enforce_single_session)   # one active session per account

    @app.context_processor
    def inject_plans():
        # billing/plans.html разчита на 'plans' — прави се include от sidebar модала
        # на много страници, не само от /billing/plans route-а, затова трябва да е
        # глобално достъпна, а не подавана ръчно от всеки отделен route.
        from app.services.plans import PLANS, FREE_PLAN, simulator_summary, simulator_summary_bg
        return dict(plans=PLANS, free_plan=FREE_PLAN, simulator_summary=simulator_summary(), simulator_summary_bg=simulator_summary_bg())

    @app.context_processor
    def inject_now_and_usage():
        import math
        from datetime import datetime
        from flask import session
        now = datetime.utcnow()
        usage_days_left = 0
        # Темата се инжектира глобално тук (реизползва вече заявения User
        # обект по-долу, нулева допълнителна DB заявка), за да може ВСЕКИ
        # темплейт да сложи data-theme="{{ user_pref_theme }}" директно при
        # ПЪРВОНАЧАЛНОТО рендиране - БЪГ ФИКС: преди темата се получаваше
        # само през async fetch('/api/test-preferences') в reading-prefs.js
        # СЛЕД като страницата вече е показала default (dark) стила -
        # видим "флаш" на грешна тема при всяко зареждане, докато fetch-ът
        # не отговори. Сега темата е налична в самия HTML отговор.
        from app.services.reading_defaults import DEFAULT_THEME, selectable_theme
        user_pref_theme = DEFAULT_THEME
        try:
            if session.get("user_id"):
                u = User.query.get(session["user_id"])
                if u and u.plan in ('basic', 'plus', 'gold') and u.plan_expires_at:
                    secs = (u.plan_expires_at - now).total_seconds()
                    usage_days_left = max(0, math.ceil(secs / 86400))
                if u and u.pref_theme:
                    user_pref_theme = selectable_theme(u.pref_theme)
        except Exception:
            pass
        return dict(now=now, usage_days_left=usage_days_left, user_pref_theme=user_pref_theme)

    with app.app_context():
        migrate_db(app)
        create_admin(app)
        create_test_user(app)

        # Изтриваме само orphan test_result редове с user_id = NULL
        try:
            from sqlalchemy import text as _text
            with db.engine.connect() as _conn:
                _conn.execute(_text('DELETE FROM test_result WHERE user_id IS NULL'))
                _conn.commit()
        except Exception as e:
            print(f"✗ Cleanup error: {e}", flush=True)

    if not app.config.get('TESTING'):
        from app.services.review_reminders import start_reminder_scheduler
        start_reminder_scheduler(app)  # седмично напомняне след "Not now" (виж review_reminders.py)

    return app
