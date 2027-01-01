from .auth import auth
from .dashboard import dashboard
from .support import support
from .user_settings import user_settings
from .test_taking import test_taking
from .test_progress import test_progress_bp
from .test_split import test_split_bp
from .tests import tests
from .all_mistakes import all_mistakes_bp
from .admin import admin
from .admin_tests_mgmt import admin_tests_mgmt
from .admin_test_pictures import admin_test_pictures
from .admin_users_mgmt import admin_users_mgmt
from .admin_promos_mgmt import admin_promos_mgmt
from .admin_reviews_mgmt import admin_reviews_mgmt
from .reviews import reviews
from .feed import feed
from .notifications import notifications
from .admin_announcements import admin_announcements
from .billing import billing
from .activate import activate_bp
from .seo import seo_bp
from .language import language_bp
from .desktop_api import desktop_api
from .desktop_web import desktop_web

def register_blueprints(app):
    app.register_blueprint(auth)
    app.register_blueprint(dashboard)
    app.register_blueprint(support)
    app.register_blueprint(user_settings)
    app.register_blueprint(test_taking)
    app.register_blueprint(test_progress_bp)
    app.register_blueprint(test_split_bp)
    app.register_blueprint(tests)
    app.register_blueprint(all_mistakes_bp)
    app.register_blueprint(admin)
    app.register_blueprint(admin_tests_mgmt)
    app.register_blueprint(admin_test_pictures)
    app.register_blueprint(admin_users_mgmt)
    app.register_blueprint(admin_promos_mgmt)
    app.register_blueprint(admin_reviews_mgmt)
    app.register_blueprint(reviews)
    app.register_blueprint(feed)
    app.register_blueprint(notifications)
    app.register_blueprint(admin_announcements)
    app.register_blueprint(billing)
    app.register_blueprint(activate_bp)
    app.register_blueprint(seo_bp)
    app.register_blueprint(language_bp)
    app.register_blueprint(desktop_api)
    app.register_blueprint(desktop_web)
