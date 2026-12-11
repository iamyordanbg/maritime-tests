"""Admin dashboard, Users card: All / Active / Passive do not count deleted accounts."""
from datetime import datetime
from werkzeug.security import generate_password_hash
from app.models.user import User
from app.services.stats import get_admin_stats


def _user(db, email, **kw):
    u = User(name=email, email=email, password=generate_password_hash('Test123'), plan='free', is_admin=False, email_verified=True, **kw)
    db.session.add(u)
    db.session.commit()
    return u


def test_deleted_users_are_not_counted(db):
    before = get_admin_stats()
    kept = _user(db, 'kept@stats.test', is_active=True)
    gone_active = _user(db, 'gone1@stats.test', is_active=True, deleted_at=datetime.utcnow())
    gone_passive = _user(db, 'gone2@stats.test', is_active=False, deleted_at=datetime.utcnow())
    try:
        after = get_admin_stats()
        assert after['total_users'] - before['total_users'] == 1
        assert after['active_users'] - before['active_users'] == 1
        assert after['demo_users'] == before['demo_users']          # passive = all - active, unchanged
    finally:
        for u in (kept, gone_active, gone_passive):
            db.session.delete(u)
        db.session.commit()
