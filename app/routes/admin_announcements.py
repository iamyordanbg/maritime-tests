"""Admin: write a message to all users. HTTP only; logic in services/announcements.py."""
from flask import Blueprint, jsonify, render_template, request

from app.services import announcements
from app.utils.decorators import admin_required

admin_announcements = Blueprint('admin_announcements', __name__, url_prefix='/admin/announcements')


@admin_announcements.route('')
@admin_required
def page():
    return render_template('admin/announcements.html', rows=announcements.all_with_read_counts(),
                           title_max=announcements.TITLE_MAX, body_max=announcements.BODY_MAX)


@admin_announcements.route('/create', methods=['POST'])
@admin_required
def create():
    if not announcements.create(request.form.get('title'), request.form.get('body')):
        return jsonify({'success': False, 'message': 'Fill in the title and the message (not too long).'}), 400
    return jsonify({'success': True})


@admin_announcements.route('/<int:announcement_id>/delete', methods=['POST'])
@admin_required
def delete(announcement_id):
    announcements.delete(announcement_id)
    return jsonify({'success': True})
