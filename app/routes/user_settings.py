"""
app/routes/user_settings.py
============================
User Settings (profile/password/notifications/delete account) — extraction-нат
от dashboard.py (Group A audit, File Limits).
"""
from app.services.i18n import translate
from flask import Blueprint, render_template, request, session, redirect, url_for, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db
from app.models.user import User
from app.utils.decorators import login_required
from app.services.account_deletion import delete_account

user_settings = Blueprint("user_settings", __name__)


@user_settings.route('/settings')
@login_required
def settings():
    user = User.query.get(session['user_id'])
    if user and user.is_admin:
        return redirect(url_for('admin.admin_dashboard'))

    from app.models.payment import Payment
    from app.models.promo import PromoCode
    from app.utils.codes import get_or_create_subscription_code
    payments = Payment.query.filter_by(user_id=user.id).order_by(Payment.paid_at.desc()).all()

    gold_codes_by_payment = {}
    for p in payments:
        if p.plan == 'gold' and p.stripe_payment_intent:
            gold_codes_by_payment[p.id] = PromoCode.query.filter_by(
                stripe_payment_intent=p.stripe_payment_intent
            ).order_by(PromoCode.id.asc()).all()

    plan_grant_codes = {g.id: get_or_create_subscription_code('plan', g.id) for g in user.active_plan_grants()}
    gold_grant_codes = {g.id: (g.promo_code or get_or_create_subscription_code('gold', g.id)) for g in user.active_gold_grants()}

    return render_template('user/settings.html', user=user, payments=payments,
                            gold_codes_by_payment=gold_codes_by_payment,
                            plan_grant_codes=plan_grant_codes,
                            gold_grant_codes=gold_grant_codes)


@user_settings.route('/settings/profile', methods=['POST'])
@login_required
def settings_profile():
    try:
        user = User.query.get(session['user_id'])
        user.nick = request.form.get('nick', '').strip()
        user.firstname = request.form.get('firstname', '').strip()
        user.lastname = request.form.get('lastname', '').strip()
        db.session.commit()
        return jsonify({'success': True, 'message': translate('✓ Profile saved')})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})


@user_settings.route('/settings/check-password', methods=['POST'])
@login_required
def check_password():
    user = User.query.get(session['user_id'])
    cur = request.form.get('current_password', '')
    valid = check_password_hash(user.password, cur)
    return jsonify({'valid': valid})


@user_settings.route('/settings/notifications', methods=['POST'])
@login_required
def settings_notifications():
    user = User.query.get(session['user_id'])
    data = request.get_json()
    user.notif_subscription = data.get('notif_subscription', True)
    db.session.commit()
    return jsonify({'success': True})


@user_settings.route('/settings/sign-out-all', methods=['POST'])
@login_required
def settings_sign_out_all():
    """Privacy > 'Sign out of all devices': ends every session of the account, this one included."""
    from app.services.session_guard import sign_out_all_devices
    user = User.query.get(session['user_id'])
    if not user:
        return jsonify({'success': False, 'message': translate('Account not found.')}), 404
    sign_out_all_devices(user)
    return jsonify({'success': True})


@user_settings.route('/settings/login-history')
@login_required
def settings_login_history():
    """Privacy > 'Sign-in history': the account's own sign-ins by IP address (last RETENTION_DAYS days)."""
    from app.services.login_history import history_payload
    return jsonify(history_payload(session['user_id'], current_id=session.get('event_id')))


@user_settings.route('/settings/export')
@login_required
def settings_export():
    """Download everything we keep about the logged-in user (JSON file)."""
    import json
    from flask import Response
    from app.services.data_export import build_user_export
    user = User.query.get(session['user_id'])
    if not user:
        return jsonify({'success': False, 'message': translate('Account not found.')}), 404
    body = json.dumps(build_user_export(user), indent=2, ensure_ascii=False)
    return Response(body, mimetype='application/json',
                    headers={'Content-Disposition': 'attachment; filename="maradtest-my-data.json"'})


@user_settings.route('/settings/avatar', methods=['GET'])
@login_required
def avatar_image():
    """The logged-in user's own photo (the URL carries ?v=<version>, so the browser may cache it)."""
    from app.services.avatar import avatar_response
    return avatar_response(User.query.get(session['user_id']))


@user_settings.route('/settings/avatar', methods=['POST'])
@login_required
def avatar_upload():
    from app.services.avatar import make_avatar, AvatarError, MAX_UPLOAD_BYTES
    user = User.query.get(session['user_id'])
    f = request.files.get('avatar')
    if not user or not f:
        return jsonify({'success': False, 'message': translate('Choose a photo first.')}), 400
    try:
        user.avatar_data = make_avatar(f.stream.read(MAX_UPLOAD_BYTES + 1))
    except AvatarError as e:
        return jsonify({'success': False, 'message': translate(str(e))}), 400
    user.avatar_version = (user.avatar_version or 0) + 1
    db.session.commit()
    return jsonify({'success': True, 'version': user.avatar_version})


@user_settings.route('/settings/avatar/remove', methods=['POST'])
@login_required
def avatar_remove():
    user = User.query.get(session['user_id'])
    if user:
        user.avatar_data = None
        user.avatar_version = 0
        db.session.commit()
    return jsonify({'success': True})


@user_settings.route('/logout-all', methods=['POST'])
@login_required
def logout_all():
    session.clear()
    return jsonify({'success': True})


@user_settings.route('/settings/delete-account', methods=['POST'])
@login_required
def delete_account_route():
    user = User.query.get(session['user_id'])
    if not user:
        return jsonify({'success': False, 'message': translate('Account not found.')})
    try:
        delete_account(user)
    except Exception:
        current_app.logger.exception('Delete account %s failed', user.id)
        return jsonify({'success': False, 'message': translate('The account could not be deleted. Nothing was changed.')})
    session.clear()
    return jsonify({'success': True})


@user_settings.route('/settings/password', methods=['POST'])
@login_required
def settings_password():
    user = User.query.get(session['user_id'])
    cur = request.form.get('current_password', '')
    new_pass = request.form.get('new_password', '')
    if not check_password_hash(user.password, cur):
        return jsonify({'success': False, 'message': translate('Wrong current password')})
    if len(new_pass) < 6:
        return jsonify({'success': False, 'message': translate('The password is too short')})
    user.password = generate_password_hash(new_pass)
    db.session.commit()
    return jsonify({'success': True, 'message': translate('✓ Password changed')})
