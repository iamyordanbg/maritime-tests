"""
app/routes/tests.py
====================
Само route-овете, които са РЕАЛНО уникални (не дублирани в dashboard.py):
преглед на резултат (/result/<id>) и оценяване на тест (/test/<id>/submit).

ВАЖНО: take_test, test_mistakes, simulator, history, submit_signal, settings*,
logout_all, admin_snapshots* бяха ТОЧНИ дубликати на route-ове в dashboard.py
(същия URL, регистриран от друг blueprint) — премахнати, защото създаваха
недетерминирано route-ване (Werkzeug решава кой да изпълни без гаранция) и
част от тях бяха счупени (undefined имена: app, Signal, MonthlySnapshot,
check_password_hash — биха гръмнали с NameError, ако някога се изпълнят).
"""

from flask import Blueprint, render_template, request, session, redirect, url_for, flash, jsonify
from app.extensions import db
from app.models.user import User
from app.models.test import Test
from app.models.result import TestResult
from app.utils.decorators import login_required
from app.services.test_parts import parse_part, PART_TYPES
import json
from datetime import datetime, timedelta

tests = Blueprint("tests", __name__)


@tests.route('/result/<int:result_id>')
@login_required
def view_result(result_id):
    """Преглед на решен тест — само за справка, без възможност за промяна"""
    from app.utils.images import inject_images
    result = TestResult.query.get_or_404(result_id)
    if result.user_id != session['user_id']:
        flash('You do not have access to this result.', 'error')
        return redirect(url_for('dashboard.user_dashboard'))

    from app.services.review_access import review_locked
    if review_locked(User.query.get(session['user_id'])):
        return redirect(url_for('dashboard.history', review_locked=1))      # Free plan: the review is for paid plans (popup on History)

    test = Test.query.get_or_404(result.test_id)
    all_questions = test.get_playable_questions()
    q_map = {str(q['id']): q for q in all_questions}

    saved_answers = json.loads(result.answers_json)
    question_ids = json.loads(result.question_ids_json) if result.question_ids_json else []

    if question_ids:
        ordered_ids = [str(qid) for qid in question_ids]
    else:
        ordered_ids = list(q_map.keys())

    review_questions = []
    for qid_str in ordered_ids:
        q = q_map.get(qid_str)
        if not q:
            continue
        selected_idx = saved_answers.get(qid_str)
        review_questions.append({
            'id': q['id'],
            'question': q['question'],
            'tag': q.get('tag'),
            'tag_title': q.get('tag_title'),
            'options': q['options'],
            'selected_idx': selected_idx,
            'has_image': q.get('has_image', False)
        })

    review_questions_with_img = inject_images(result.test_id, [
        {'id': q['id'], 'has_image': q['has_image'], 'options': q['options']} for q in review_questions
    ])
    img_map = {str(q['id']): q.get('image') for q in review_questions_with_img if q.get('image')}
    for q in review_questions:
        if str(q['id']) in img_map:
            q['image'] = img_map[str(q['id'])]

    from app.services.all_mistakes import TEST_TYPE_LABELS as type_labels

    # #N трябва да е поредният номер на ТОЗИ тест само за текущия
    # потребител (1-вия му решен = #1 и т.н.), не суровото TestResult.id
    # (database primary key, глобален за всички потребители) - виж същата
    # поправка в api_history() (dashboard.py).
    user_result_ids_asc = [r.id for r in TestResult.query
                           .filter_by(user_id=result.user_id)
                           .order_by(TestResult.taken_at.asc()).all()]
    user_seq = (user_result_ids_asc.index(result.id) + 1) if result.id in user_result_ids_asc else result.id

    return render_template('user/result_review.html',
                           test=test, result=result, user_seq=user_seq,
                           questions=review_questions,
                           test_type_label=type_labels.get(result.test_type, 'Test'))


@tests.route('/test/<int:test_id>/submit', methods=['POST'])
@login_required
def submit_test(test_id):
    try:
        return _submit_test_impl(test_id)
    except Exception as e:
        import traceback
        traceback.print_exc()
        db.session.rollback()
        return jsonify({
            'error': 'server_error',
            'message': 'An unexpected error occurred while saving the result. Please try again or contact support.',
            'debug': str(e)
        }), 500


def _submit_test_impl(test_id):
    test = Test.query.get_or_404(test_id)
    all_questions = test.get_playable_questions()
    answers = request.json.get('answers', {})
    test_type = request.json.get('test_type', 'test')
    question_ids = request.json.get('question_ids', [])
    # Solved part (2 of 3) of a very large test - saved on the result; only for Test / Mix
    part, part_of = parse_part(request.json.get('part'), request.json.get('part_of'), len(all_questions)) if test_type in PART_TYPES else (None, None)

    answers_normalized = {str(k): int(v) for k, v in answers.items()}

    if question_ids:
        qid_set = set(str(qid) for qid in question_ids)
        questions = [q for q in all_questions if str(q['id']) in qid_set]
    else:
        questions = all_questions

    score = 0
    for q in questions:
        q_id = str(q['id'])
        selected = answers_normalized.get(q_id)
        if selected is not None:
            try:
                if q['options'][int(selected)]['isCorrect']:
                    score += 1
            except (IndexError, KeyError):
                pass

    total = len(questions)
    percent = round((score / total) * 100, 1) if total > 0 else 0
    wrong = total - score
    if test_type == 'simulator':
        passed = (wrong <= round(total * 0.10)) or (percent >= 90)
    else:
        passed = percent >= 90

    duration = request.json.get('duration', 0)

    # Defense-in-depth: дори ако UI-то е позволило зареждане (напр. директно
    # API извикване, заобикалящо /test/<id>), не позволяваме submit ако
    # достъпът е ЗАКЛЮЧЕН (изтекло време ИЛИ изчерпан лимит от тестове).
    # ВАЖНО (бъг поправка): test_access_lock() е ЗА ПРЕМИУМ grant-ове
    # (Gold/Basic/Plus). Преди тук се викаше за ВСЕКИ не-admin потребител,
    # включително ЧИСТ Free потребител, който Е ИМАЛ premium план кога да е
    # в миналото (дори отдавна изтекъл) - неговият fallback
    # ('has_ever_had_any_grant') връщаше LOCKED=True погрешно и за
    # легитимно Free предаване, чийто достъп вече е коректно проверен по-
    # рано (library_test_id + library_simulator_available()). Резултат:
    # submit_test() връщаше 403 error JSON БЕЗ score/percent полета,
    # клиентът показваше "undefined%" / "NaN" вместо реалния резултат.
    user = User.query.get(session['user_id'])
    owning_grant = None
    # All Mistakes: достъп, отключване и режим (активен абонамент / платен достъп) по правилата в
    # app/services/all_mistakes.py. По платен достъп важи собствен брояч, не квотата на плана.
    skip_quota = False
    if test_type == 'all_mistakes' and user and not user.is_admin:
        from app.services.all_mistakes import submit_decision
        error, message, skip_quota = submit_decision(user, test_id)
        if error:
            return jsonify({'error': error, 'message': message}), 403
    if user and not user.is_admin and user.has_active_plan() and not skip_quota:
        from app.utils.grants import test_access_lock
        locked, owning_grant = test_access_lock(user, test_id)
        if locked:
            return jsonify({
                'error': 'quota_exceeded',
                'message': 'You have reached the question-solving limit for this plan. If you want to continue preparing, please activate a new subscription!'
            }), 403

    # Defense-in-depth: предотвратява дублиран TestResult при повторен
    # identичен submit в кратък времеви прозорец (напр. browser back-button
    # + bfcache-restored disabled=false state на submit бутона, double-click,
    # network retry). Реален случай: потребител създаде 3 идентични записа
    # за ЕДИН решен тест (същия score/total/answers), защото клиентският
    # бутон погрешно се re-enable-ваше след успешен submit (виж test.js
    # фикса) - тук е server-side защитата в дълбочина, за да не разчитаме
    # само на client-side поведение занапред.
    _dedupe_cutoff = datetime.utcnow() - timedelta(seconds=30)
    _answers_json = json.dumps(answers_normalized)
    duplicate = (TestResult.query
                 .filter(TestResult.user_id == session['user_id'],
                         TestResult.test_id == test_id,
                         TestResult.test_type == test_type,
                         TestResult.answers_json == _answers_json,
                         TestResult.taken_at >= _dedupe_cutoff)
                 .order_by(TestResult.taken_at.desc())
                 .first())
    if duplicate:
        return jsonify({'score': duplicate.score, 'total': duplicate.total,
                         'percent': duplicate.percent, 'passed': duplicate.passed,
                         'result_id': duplicate.id})

    # ПОСТОЯНЕН пореден номер за ТОЗИ потребител - записва се ВЕДНЪЖ тук,
    # никога не се преизчислява от оцелелите редове по-късно. Затова, дори
    # ако стари резултати бъдат изтрити (напр. Free сесия, изтекла и
    # почистена), номерацията на бъдещите резултати не се разбърква назад.
    if user:
        user.lifetime_test_count = (user.lifetime_test_count or 0) + 1
        next_seq = user.lifetime_test_count
    else:
        next_seq = None

    result = TestResult(
        user_id=session['user_id'],
        test_id=test_id,
        score=score, total=total,
        percent=percent, passed=passed,
        answers_json=json.dumps(answers_normalized),
        test_type=test_type,
        duration=duration,
        question_ids_json=json.dumps(question_ids),
        user_seq=next_seq,
        part=part,
        part_of=part_of,
    )
    db.session.add(result)

    # Намаляваме брояча на тестовете — от правилния grant (Gold/PlanGrant), не глобално
    if user and user.is_active:
        if user.is_admin or skip_quota:
            pass
        elif owning_grant:
            owning_grant.tests_used = (owning_grant.tests_used or 0) + 1
        else:
            if user.tests_used is None:
                user.tests_used = 0
            user.tests_used += 1

    # Free-план симулатор: 1/ден лимит - вече се "изразходва" тук, при
    # РЕАЛЕН submit, а не при простото зареждане на /simulator страницата
    # (виж app/routes/dashboard.py::simulator). Поправка на бъг: преди
    # това потребител, отворил симулатора без да отговори и излязъл, губеше
    # дневния си лимит без резултат в историята.
    if user and not user.is_admin and test_type == 'simulator' and not user.has_active_plan():
        from datetime import datetime as _dt
        user.library_last_simulator_at = _dt.utcnow()

    db.session.commit()

    return jsonify({'score': score, 'total': total, 'percent': percent, 'passed': passed,
                     'result_id': result.id})
