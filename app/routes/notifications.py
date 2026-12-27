"""
app/routes/notifications.py
===========================
The Notifications pop-up: messages from the administrator (services/announcements.py) and replies to the
user's comments (services/feed.py). HTTP only.
"""
from flask import Blueprint, jsonify, session
from app.extensions import db
from app.models.user import User
from app.utils.decorators import login_required
from app.services import announcements, feed as feed_service

notifications = Blueprint('notifications', __name__)


def _user():
    return db.session.get(User, session['user_id'])


def _utc(dt):
    return dt.isoformat(timespec='seconds') + 'Z'          # the browser shows it in the user's own time


@notifications.route('/notifications')
@login_required
def list_notifications():
    rows, _ = feed_service.notifications_for(session['user_id'])
    items = [{
        'source': 'post', 'id': n.id, 'post_id': n.post_id, 'post_title': n.post.title if n.post else '',
        'comment_id': n.comment_id, 'kind': n.kind, 'actor': n.actor_name, 'body': n.body,
        'is_read': n.is_read, 'created_at': _utc(n.created_at),
    } for n in rows]
    items += [{
        'source': 'admin', 'id': a.id, 'title': a.title, 'body': a.body,
        'is_read': is_read, 'created_at': _utc(a.created_at),
    } for a, is_read in announcements.list_for(_user())]
    items.sort(key=lambda i: i['created_at'], reverse=True)
    return jsonify({'unread': sum(1 for i in items if not i['is_read']), 'items': items})


@notifications.route('/notifications/unread')
@login_required
def unread_count():
    replies = feed_service.notifications_for(session['user_id'], limit=1)[1]
    return jsonify({'count': replies + announcements.unread_count(_user())})


@notifications.route('/notifications/read', methods=['POST'])
@login_required
def read_all():
    feed_service.mark_read(session['user_id'])
    announcements.mark_read(_user())
    return jsonify({'ok': True})


@notifications.route('/notifications/<int:notification_id>/read', methods=['POST'])
@login_required
def read_one(notification_id):
    feed_service.mark_read(session['user_id'], notification_id)
    return jsonify({'ok': True})


@notifications.route('/notifications/announcements/<int:announcement_id>/read', methods=['POST'])
@login_required
def read_announcement(announcement_id):
    announcements.mark_read(_user(), announcement_id)
    return jsonify({'ok': True})
