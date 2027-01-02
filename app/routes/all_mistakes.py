"""
app/routes/all_mistakes.py
==========================
Страница "All Mistakes", преглед на грешките, решаване и платен достъп след изтичане на абонамента.
Само HTTP - правилата са в app/services/all_mistakes.py и all_mistakes_pass.py.
"""
import random

from flask import Blueprint, render_template, session, redirect, url_for, flash, request, current_app, jsonify
from app.extensions import db
from app.models.user import User
from app.models.test import Test
from app.utils.decorators import login_required
from app.utils.fresh import fresh
from app.utils.grants import test_access_lock
from app.services import all_mistakes as svc
from app.services.test_progress import started_buttons, unfinished
from app.services import all_mistakes_pass as passes
from app.services.department_access import note_opened
from app.services.desktop_scope import scope_for_request
from app.services.plans import ALL_MISTAKES
from app.services.test_progress import questions_to_resume
from app.services.hyphenation import page_questions

all_mistakes_bp = Blueprint("all_mistakes", __name__)

PAGE = 'all_mistakes.all_mistakes_page'


def _unlocked_entitlement(user, test_id):
    """(entitlement, redirect) - redirect е готов отговор, когато няма достъп или още е заключен."""
    ent = svc.entitlement_for_test(user, test_id)
    if ent is None:
        flash('All Mistakes is not included in your plan for this test.', 'warning')
        return None, redirect(url_for(PAGE))
    if ent['mode'] == 'offer':  # планът няма функцията - заключена, достъп само срещу допълнително плащане
        return None, redirect(url_for('all_mistakes.unlock_page', test_id=test_id))
    solved, needed = svc.unlock_progress(user.id, test_id, ent['start'])
    if not svc.is_open(user.id, test_id, ent):
        flash(f'Solve {needed - solved} more Test or Mix run(s) of this test to unlock All Mistakes.', 'warning')
        return None, redirect(url_for(PAGE))
    return ent, None


@all_mistakes_bp.route('/all-mistakes')
@login_required
def all_mistakes_page():
    user = User.query.get(session['user_id'])
    rows = svc.summary(user, scope=scope_for_request(user))
    return fresh(render_template('user/all_mistakes.html', user=user, rows=rows, locked=not rows, started=started_buttons(unfinished(user))))


@all_mistakes_bp.route('/all-mistakes/<int:test_id>/review')
@login_required
def review_all_mistakes(test_id):
    """Само преглед: въпросите, сгрешени по теста, с верните отговори. Достъпен във всички режими."""
    user = User.query.get(session['user_id'])
    test = Test.query.get_or_404(test_id)
    ent, redirect_resp = _unlocked_entitlement(user, test_id)
    if redirect_resp:
        return redirect_resp
    wrong_ids = svc.mistakes_of(user.id, test, ent)
    questions = page_questions(test_id, [q for q in test.get_playable_questions() if str(q['id']) in wrong_ids])
    excluded = svc.excluded_ids(user.id, test_id)
    return render_template('user/all_mistakes_review.html', user=user, test=test, questions=questions, excluded=excluded,
                           mode=ent['mode'], ends_at=ent['ends_at'])


@all_mistakes_bp.route('/test/<int:test_id>/all-mistakes')
@login_required
def start_all_mistakes(test_id):
    user = User.query.get(session['user_id'])
    test = Test.query.get_or_404(test_id)
    ent, redirect_resp = _unlocked_entitlement(user, test_id)
    if redirect_resp:
        return redirect_resp
    if ent['mode'] == 'review':  # абонаментът е изтекъл - решаването иска платен достъп
        return redirect(url_for('all_mistakes.unlock_page', test_id=test_id))
    if ent['mode'] == 'pass':
        if svc.pass_runs_used(user.id, ent['pass_']) >= ent['pass_'].quota:
            flash('You have used all solves of your All Mistakes access.', 'warning')
            return redirect(url_for(PAGE))
    else:  # активен абонамент: всяко решаване харчи 1 кредит
        locked, _grant = test_access_lock(user, test_id)
        note_opened(user, test)
        db.session.commit()  # test_access_lock може да обвърже чакащ grant
        if locked:
            return redirect(url_for('dashboard.user_dashboard', quota_exceeded=1))

    # Load asks all the mistakes, by number or shuffled (setting in the test, js/question-order.js; ?order=mix = runs left before it); "Mistakes" = only what was wrong in its last runs, always shuffled
    run_type = {'mix': svc.RUN_MIX, 'mistakes': svc.RUN_WRONG}.get(request.args.get('order'), svc.RUN_TEST)
    collected = svc.mistakes_of(user.id, test, ent)
    all_wrong = svc.again(user.id, test, ent)[1] if run_type == svc.RUN_WRONG else collected
    excluded = svc.excluded_ids(user.id, test_id)
    if run_type == svc.RUN_WRONG:
        all_wrong -= excluded          # the questions are chosen only in Load
    if not all_wrong:
        flash('No mistakes in your last All Mistakes runs.' if run_type == svc.RUN_WRONG
              else 'No mistakes yet - questions you answer wrongly will appear here.', 'success')
        return redirect(url_for(PAGE))
    wrong_ids = all_wrong - excluded
    if not wrong_ids:
        wrong_ids = all_wrong          # the questions are chosen on this page: it opens with all of them, switched off
    questions = page_questions(test_id, [q for q in test.get_playable_questions() if str(q['id']) in wrong_ids])
    shuffle = run_type != svc.RUN_TEST or user.pref_mistakes_order == 'mix'
    kept = questions_to_resume(user, test, run_type) if 'resume' in request.args else []
    if kept:          # an unfinished run goes on with its own questions
        questions, wrong_ids = page_questions(test_id, kept), {str(q['id']) for q in kept}
    elif shuffle:
        random.shuffle(questions)
    # Load has "Choose questions" in the header of the test (js/choose-questions.js), Mistakes does not
    mine = [q for q in test.get_playable_questions() if str(q['id']) in all_wrong]
    choice = None if run_type == svc.RUN_WRONG else {
        'order': [q['id'] for q in mine], 'off': [q['id'] for q in mine if str(q['id']) in excluded],
        'hidden': page_questions(test_id, [q for q in mine if str(q['id']) not in wrong_ids])}
    return render_template('user/test.html', test=test, questions=questions, shuffle=shuffle,
                           test_type=svc.TEST_TYPE, run_type=run_type, choice=choice, collected=len(collected), is_demo=False)


@all_mistakes_bp.route('/all-mistakes/<int:test_id>/exclude', methods=['POST'])
@login_required
def exclude_question(test_id):
    """Маха (excluded=true) или връща въпрос от решаването на All Mistakes; във 'View answers' остава."""
    user = User.query.get(session['user_id'])
    test = Test.query.get_or_404(test_id)
    ent = svc.entitlement_for_test(user, test_id)
    if ent is None or ent['mode'] == 'offer' or not svc.is_open(user.id, test_id, ent):
        return jsonify({'success': False, 'message': 'Not available.'}), 403
    data = request.get_json(silent=True) or {}
    if 'question_id' not in data or not svc.set_excluded(user.id, test, ent, data['question_id'], bool(data.get('excluded'))):
        return jsonify({'success': False, 'message': 'Unknown question.'}), 400
    return jsonify({'success': True, 'included': len(svc.solve_ids(user.id, test, ent)),
                    'total': len(svc.mistakes_of(user.id, test, ent))})


@all_mistakes_bp.route('/all-mistakes/<int:test_id>/unlock')
@login_required
def unlock_page(test_id):
    """Оферта за платения достъп (планът няма функцията, или абонаментът е изтекъл и тя е била включена)."""
    user = User.query.get(session['user_id'])
    test = Test.query.get_or_404(test_id)
    if not passes.can_buy(user, test_id):
        return redirect(url_for(PAGE))
    ent = svc.entitlement_for_test(user, test_id)
    not_in_plan = ent['mode'] == 'offer'
    return render_template('user/all_mistakes_unlock.html', user=user, test=test, cfg=ALL_MISTAKES,
                           not_in_plan=not_in_plan, price=passes.price_for('offer' if not_in_plan else 'renew'))


@all_mistakes_bp.route('/all-mistakes/<int:test_id>/checkout', methods=['POST'])
@login_required
def checkout(test_id):
    user = User.query.get(session['user_id'])
    if not passes.can_buy(user, test_id):
        return redirect(url_for(PAGE))
    base = request.host_url.rstrip('/')  # реалният домейн (production или PR preview)
    success = f"{base}{url_for('all_mistakes.purchased')}?session_id={{CHECKOUT_SESSION_ID}}"
    url = passes.create_checkout(user, test_id, success, f"{base}{url_for(PAGE)}")
    if not url:
        flash('Could not connect to Stripe. Please try again.', 'error')
        return redirect(url_for('all_mistakes.unlock_page', test_id=test_id))
    return redirect(url)


@all_mistakes_bp.route('/all-mistakes/purchased')
@login_required
def purchased():
    """Stripe пренасочва тук след плащане; проверяваме сесията (идемпотентно, както /billing/success)."""
    session_id = request.args.get('session_id', '')
    if session_id:
        from app.services.stripe import verify_and_grant_checkout_session
        ok, message = verify_and_grant_checkout_session(session_id)
        if ok:
            flash('Payment received - your All Mistakes access is active.', 'success')
        else:
            current_app.logger.warning(f"all-mistakes purchase verify failed: {message}")
            flash('We could not confirm the payment yet. If you were charged, contact support.', 'error')
    return redirect(url_for(PAGE))
