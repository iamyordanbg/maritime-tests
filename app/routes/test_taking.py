"""
app/routes/test_taking.py
==========================
Test/Mix/Mistakes/Simulator/Demo/Image serving — extraction-нат от
dashboard.py (Group A audit, File Limits).
"""
import json
from flask import Blueprint, render_template, request, session, redirect, url_for, flash, jsonify
from app.extensions import db
from app.models.user import User
from app.models.test import Test
from app.models.result import TestResult
from app.utils.decorators import login_required
from app.utils.images import inject_images
from app.services.plans import simulator_for
from app.services.demo import DEMO_ANSWER_LIMIT, DEMO_MODES, public_questions
from app.services.hyphenation import soften_questions
from app.services.simulator_pick import pick_questions, seen_counts
from app.services.test_parts import parse_part, part_slice
from app.permissions.roles import user_can_access_test

test_taking = Blueprint("test_taking", __name__)


@test_taking.route('/test/<int:test_id>')
@login_required
def take_test(test_id):
    import random as rnd
    from app.utils.grants import test_access_lock
    user = User.query.get(session['user_id'])
    test = Test.query.get_or_404(test_id)
    if not user_can_access_test(user, test):
        flash('This test is not available in your plan. Choose it in the Library or upgrade.', 'warning')
        return redirect(url_for('dashboard.library'))
    # user_can_access_test() може да е задействала library_refresh_if_expired()
    # (изтичане на library прозорец + триене на стари TestResult редове) -
    # тя не commit-ва сама, за разлика от предишната локална версия тук.
    db.session.commit()
    locked, _owning_grant = test_access_lock(user, test_id)
    if locked:
        return redirect(url_for('dashboard.user_dashboard', quota_exceeded=1))
    questions = test.get_playable_questions()
    part, part_of = parse_part(request.args.get('part'), request.args.get('of'), len(questions))   # part 2 of 3 of a very large test, else the whole test
    questions = inject_images(test_id, part_slice(questions, part, part_of))
    shuffle = request.args.get('shuffle') == 'true'
    if shuffle:
        questions = list(questions)
        rnd.shuffle(questions)
    is_free_plan = not user.is_admin and not user.has_active_plan()
    test_type = 'mix' if shuffle else 'test'
    return render_template('user/test.html', test=test, questions=questions, shuffle=shuffle, test_type=test_type, is_free_plan=is_free_plan, is_demo=False, part=part, part_of=part_of)


@test_taking.route('/test/<int:test_id>/mistakes')
@login_required
def test_mistakes(test_id):

    import random as rnd
    from app.permissions.roles import user_can_access_mistakes
    from app.utils.grants import test_access_lock
    user = User.query.get(session['user_id'])
    test = Test.query.get_or_404(test_id)
    if not user_can_access_mistakes(user, test):
        flash('This test is not available in your plan. Choose it in the Library or upgrade.', 'warning')
        return redirect(url_for('dashboard.library'))
    # user_can_access_mistakes()->user_can_access_test() може да е задействала
    # library_refresh_if_expired() (изтичане на прозорец + триене на стари
    # TestResult редове) - тя не commit-ва сама.
    db.session.commit()
    locked, _owning_grant = test_access_lock(user, test_id)
    if locked:
        return redirect(url_for('dashboard.user_dashboard', quota_exceeded=1))

    # Намери grant-а, който притежава ТОЗИ тест — резултатите преди неговата
    # активация не се броят (иначе стар план на същия test_id лъжливо отключва).
    grant_activated_at = None
    for g in user.active_gold_grants():
        if test_id in g.test_id_list():
            grant_activated_at = g.activated_at
            break
    if grant_activated_at is None:
        for g in user.active_plan_grants():
            if g.library_test_id == test_id:
                grant_activated_at = g.activated_at
                break

    # Вземи последните 2 резултата от обикновен тест или микс, СЛЕД активацията на grant-а
    results_query = TestResult.query.filter_by(
        user_id=session['user_id'],
        test_id=test_id
    ).filter(
        TestResult.test_type.in_(['test', 'mix'])
    )
    if grant_activated_at:
        results_query = results_query.filter(TestResult.taken_at >= grant_activated_at)
    last_results = results_query.order_by(TestResult.taken_at.desc()).limit(2).all()

    if len(last_results) < 2:
        flash('You need at least 2 completed tests (Test or Mix) to use this feature', 'error')
        return redirect(url_for('dashboard.user_dashboard'))

    # Събери грешно отговорените въпроси
    all_questions = test.get_playable_questions()
    q_map = {str(q['id']): q for q in all_questions}

    # Въпрос се включва в грешките ако е грешен в ПОНЕ ЕДИН от последните 2 теста
    # Въпрос се премахва само ако е верен И В ДВАТА последни теста

    # Намери всички въпроси отговорени в двата теста
    answered_in = [{}, {}]  # {q_id: is_correct} за всеки тест
    for i, result in enumerate(last_results):
        answers = json.loads(result.answers_json)
        for q_id_str, o_idx in answers.items():
            q = q_map.get(str(q_id_str))
            if q:
                try:
                    is_correct = q['options'][int(o_idx)]['isCorrect']
                    answered_in[i][str(q_id_str)] = is_correct
                except (IndexError, KeyError):
                    answered_in[i][str(q_id_str)] = False

    wrong_ids = set()
    all_answered = set(answered_in[0].keys()) | set(answered_in[1].keys())

    for q_id_str in all_answered:
        correct_in_0 = answered_in[0].get(q_id_str, None)
        correct_in_1 = answered_in[1].get(q_id_str, None)

        # Грешен ако е грешен в поне един тест
        # Верен само ако е верен в ДВАТА теста
        if correct_in_0 is False or correct_in_1 is False:
            wrong_ids.add(q_id_str)
        elif correct_in_0 is None or correct_in_1 is None:
            # Отговорен само в един тест — включи ако е грешен
            val = correct_in_0 if correct_in_0 is not None else correct_in_1
            if not val:
                wrong_ids.add(q_id_str)

    if not wrong_ids:
        flash('You have no mistakes from your last 2 tests!', 'success')
        return redirect(url_for('dashboard.user_dashboard'))

    # Вземи въпросите с грешки
    wrong_questions = [q for q in all_questions if str(q['id']) in wrong_ids]
    wrong_questions = inject_images(test_id, wrong_questions)
    rnd.shuffle(wrong_questions)

    return render_template('user/test.html', test=test, questions=wrong_questions,
                         shuffle=True, test_type='mistakes', is_demo=False)


@test_taking.route('/test/<int:test_id>/simulator')
@login_required
def simulator(test_id):

    from app.utils.grants import test_access_lock
    user = User.query.get(session['user_id'])
    test = Test.query.get_or_404(test_id)

    if user.is_admin:
        pass
    elif not user.has_active_plan():
        if user.library_refresh_if_expired():
            db.session.commit()
        if not (user.library_window_active() and user.library_test_id == test_id):
            flash('This is not your actively selected test in the Library. Open its card and press the select button to unlock the Simulator for it.', 'warning')
            return redirect(url_for('dashboard.library'))
        if user.library_quota_remaining() <= 0:
            return redirect(url_for('dashboard.user_dashboard', quota_exceeded=1))
        if not user.library_simulator_available():
            # Free план: 1 симулатор на ден. Редиректваме с
            # ?sim_limit_reached=1 - вече съществуващ механизъм
            # (showSimLimitModal() в dashboard.js), показва popup с
            # обяснение на дневния лимит + CTA към абонамент, вместо
            # предишния тих redirect без обяснение.
            return redirect(url_for('dashboard.user_dashboard', sim_limit_reached=1))
        # ВАЖНО (бъг поправка): library_last_simulator_at СЕ ЗАПИСВА едва при
        # реален SUBMIT (виж submit_test в app/routes/tests.py), НЕ тук при
        # обикновено зареждане на страницата. Преди тази поправка
        # потребител, който само отваря симулатора и НЕ отговори на нито
        # един въпрос (после затваря страницата/акаунта), губеше дневния си
        # лимит без резултат в историята - сериозен бъг, докладван от
        # потребител. Сега лимитът се "изразходва" само при действително
        # завършен и предаден тест.
    else:
        locked, _owning_grant = test_access_lock(user, test_id)
        if locked:
            return redirect(url_for('dashboard.user_dashboard', quota_exceeded=1))

    questions = test.get_playable_questions()
    questions = inject_images(test_id, questions)
    sim = simulator_for(test.level)  # брой въпроси и минути според нивото на теста (plans.py)
    # покриване на целия тест: най-рядко виждани въпроси първи (виж services/simulator_pick.py), разбъркани
    questions = pick_questions(questions, sim['questions'], seen_counts(user.id, test_id))
    if test.administration == 'BG':
        questions = soften_questions(questions)        # soft hyphens: the phone layout breaks long words instead of leaving gaps
    is_free_plan = not user.is_admin and not user.has_active_plan()
    return render_template('user/simulator.html', test=test, questions=questions, time_limit=sim['minutes'], is_free_plan=is_free_plan)


# Реклами в публичното демо (Try free demo): изключени за сега. За да се върнат — True.
DEMO_SHOWS_ADS = False


@test_taking.route('/demo/test/<int:test_id>')
def demo_test(test_id):
    """Публично демо (Try free demo, без регистрация): Test, Mix или Simulator на ВСЕКИ тест.
    Въпросите са без верните отговори, нищо не се праща към сървъра и не се записва; лимит DEMO_ANSWER_LIMIT отговора."""
    import random as rnd
    if 'user_id' in session:
        # The 10-answer demo and its sign-up popup are only for visitors without an account: a signed-in user gets the normal page (access by plan)
        mode = request.args.get('mode', 'simulator')
        if mode == 'simulator':
            return redirect(url_for('test_taking.simulator', test_id=test_id))
        return redirect(url_for('test_taking.take_test', test_id=test_id, shuffle='true' if mode == 'mix' else None))
    test = Test.query.get_or_404(test_id)
    mode = request.args.get('mode', 'simulator')
    if mode not in DEMO_MODES:
        return redirect(url_for('auth.demo'))
    questions = list(inject_images(test_id, test.get_playable_questions()))
    if mode == 'simulator':
        rnd.shuffle(questions)
        sim = simulator_for(test.level)
        questions = public_questions(questions[:sim['questions']])      # без верните отговори — в браузъра не стига нищо, което ги издава
        if test.administration == 'BG':
            questions = soften_questions(questions)
        return render_template('user/simulator.html', test=test, questions=questions, time_limit=sim['minutes'], is_demo=True,
                               is_free_plan=DEMO_SHOWS_ADS, demo_limit=DEMO_ANSWER_LIMIT)
    if mode == 'mix':
        rnd.shuffle(questions)
    return render_template('user/test.html', test=test, questions=public_questions(questions), shuffle=(mode == 'mix'), test_type=mode,
                           is_free_plan=DEMO_SHOWS_ADS, is_demo=True, demo_limit=DEMO_ANSWER_LIMIT)


@test_taking.route('/qimage/<int:test_id>/<path:filename>')
def serve_qimage(test_id, filename):
    """Legacy route — все още активен за снимки, останали в Postgres
    (storage='db'), и като fallback за стари линкове/кеш в браузъра.
    Новите снимки (storage='r2') вече идват директно от R2 URL, инжектиран
    от inject_images() — този route не се удря за тях в нормалния поток."""
    from flask import abort, Response, redirect
    from app.utils.images import get_image_bytes
    from app.models.test import TestImage
    from app.utils import r2_storage
    try:
        question_id = int(filename.rsplit('.', 1)[0])
    except (ValueError, IndexError):
        abort(404)

    row = TestImage.query.filter_by(test_id=test_id, question_id=question_id).first()
    if row and row.storage == 'r2' and row.r2_key:
        return redirect(r2_storage.public_url_for(row.r2_key), code=301)

    result = get_image_bytes(test_id, question_id)
    if not result:
        abort(404)
    img_bytes, fmt = result
    mimetype = 'image/png' if fmt == 'png' else 'image/jpeg'
    resp = Response(img_bytes, mimetype=mimetype)
    resp.headers['Cache-Control'] = 'public, max-age=2592000'  # 30 дни, снимките не се менят
    return resp
