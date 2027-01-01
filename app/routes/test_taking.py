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
from app.services.plans import simulator_for
from app.services.demo import DEMO_ANSWER_LIMIT, DEMO_MODES, answers_blocked, correct_index, public_questions
from app.services.test_progress import questions_to_resume
from app.services.simulator_pick import pick_questions, seen_counts
from app.permissions.roles import user_can_access_test
from app.services.department_access import covers, note_opened, refuses
from app.services.hyphenation import page_questions
from app.services.test_split import active_split, kind_of, menu_of, next_part, open_part, questions_of, start_of

test_taking = Blueprint("test_taking", __name__)


def _kept(user, test, kind):
    """?resume=1: the questions of the unfinished test, in the order they had; [] = a new one."""
    return questions_to_resume(user, test, kind) if 'resume' in request.args else []


@test_taking.route('/test/<int:test_id>')
@login_required
def take_test(test_id):
    import random as rnd
    from app.utils.grants import test_access_lock
    user = User.query.get(session['user_id'])
    test = Test.query.get_or_404(test_id)
    if not user_can_access_test(user, test):
        flash('This department is closed on your plan.' if refuses(user, test_id) else 'This test is not available in your plan. Choose it in the Library or upgrade.', 'warning')
        return redirect(url_for('dashboard.library'))
    # user_can_access_test() може да е задействала library_refresh_if_expired()
    # (изтичане на library прозорец + триене на стари TestResult редове) -
    # тя не commit-ва сама, за разлика от предишната локална версия тук.
    note_opened(user, test)          # a test opened by address goes to Home
    db.session.commit()
    locked, _owning_grant = test_access_lock(user, test_id)
    if locked:
        return redirect(url_for('dashboard.user_dashboard', quota_exceeded=1))
    mix, part, split = request.args.get('shuffle') == 'true', request.args.get('part', type=int), None
    program = 'desktop_device' in session          # the Windows program: whole tests, Mix from its own button
    asked, first = test.get_playable_questions(), 1
    total = len(asked)
    if part is None and not mix and not program:
        on = active_split(user.id, test_id)
        if on:          # solved in parts: the one that was started, or the next one
            return redirect(url_for('test_taking.take_test', test_id=test_id, part=next_part(on)))
    if part is not None:          # one part of a split test (services/test_split.py)
        split = open_part(user.id, test_id, part)
        if not split:
            return redirect(url_for('dashboard.user_dashboard'))
        first = start_of(total, part, split.parts) + 1
        asked = questions_of(asked, part, split.parts)
    test_type = 'part' if split else 'mix' if mix else 'test'
    run_type = kind_of(part, split.parts) if split else test_type
    # "Order of the questions" in the settings of the test (js/question-order.js); the numbers stay the ones of the whole test
    numbers = None if mix or program else {q['id']: n for n, q in enumerate(asked, first)}
    shuffle = mix or (numbers is not None and user.pref_test_order == 'mix')
    kept = _kept(user, test, run_type)
    questions = page_questions(test_id, kept or asked)
    if shuffle and not kept:
        questions = list(questions)
        rnd.shuffle(questions)
    is_free_plan = not user.is_admin and not user.has_active_plan()
    return render_template('user/test.html', test=test, questions=questions, shuffle=shuffle, test_type=test_type, run_type=run_type,
                           numbers=numbers, split=split, part=part,
                           parts_menu=None if mix or program else menu_of(user, test_id, total, part), is_free_plan=is_free_plan, is_demo=False)


@test_taking.route('/test/<int:test_id>/mistakes')
@login_required
def test_mistakes(test_id):

    import random as rnd
    from app.permissions.roles import user_can_access_mistakes
    from app.utils.grants import test_access_lock
    user = User.query.get(session['user_id'])
    test = Test.query.get_or_404(test_id)
    if not user_can_access_mistakes(user, test):
        flash('This department is closed on your plan.' if refuses(user, test_id) else 'This test is not available in your plan. Choose it in the Library or upgrade.', 'warning')
        return redirect(url_for('dashboard.library'))
    # user_can_access_mistakes()->user_can_access_test() може да е задействала
    # library_refresh_if_expired() (изтичане на прозорец + триене на стари
    # TestResult редове) - тя не commit-ва сама.
    note_opened(user, test)
    db.session.commit()
    locked, _owning_grant = test_access_lock(user, test_id)
    if locked:
        return redirect(url_for('dashboard.user_dashboard', quota_exceeded=1))

    kept = _kept(user, test, 'mistakes')
    if kept:
        return render_template('user/test.html', test=test, questions=page_questions(test_id, kept), shuffle=True, test_type='mistakes', is_demo=False)

    # Намери grant-а, който притежава ТОЗИ тест — резултатите преди неговата
    # активация не се броят (иначе стар план на същия test_id лъжливо отключва).
    grant_activated_at = None
    for g in user.active_gold_grants() + user.active_plan_grants():
        if covers(g, test_id):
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
    # Въпрос се включва в грешките, ако е грешен в ПОНЕ ЕДИН от последните 2 теста
    from app.services.mistakes import wrong_in
    wrong_ids = wrong_in(all_questions, last_results)

    if not wrong_ids:
        flash('You have no mistakes from your last 2 tests!', 'success')
        return redirect(url_for('dashboard.user_dashboard'))

    # Вземи въпросите с грешки
    wrong_questions = [q for q in all_questions if str(q['id']) in wrong_ids]
    wrong_questions = page_questions(test_id, wrong_questions)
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
        if refuses(user, test_id):
            flash('This department is closed on your plan.', 'warning')
            return redirect(url_for('dashboard.library'))
        note_opened(user, test)
        db.session.commit()
        locked, _owning_grant = test_access_lock(user, test_id)
        if locked:
            return redirect(url_for('dashboard.user_dashboard', quota_exceeded=1))

    kept = _kept(user, test, 'simulator')
    questions = page_questions(test_id, kept or test.get_playable_questions())
    sim = simulator_for(test.level)  # брой въпроси и минути според нивото на теста (plans.py)
    # покриване на целия тест: най-рядко виждани въпроси първи (виж services/simulator_pick.py), разбъркани
    if not kept:
        questions = pick_questions(questions, sim['questions'], seen_counts(user.id, test_id))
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
    questions = list(page_questions(test_id, test.get_playable_questions()))
    if mode == 'simulator':
        rnd.shuffle(questions)
        sim = simulator_for(test.level)
        questions = public_questions(questions[:sim['questions']])      # без верните отговори — в браузъра не стига нищо, което ги издава
        return render_template('user/simulator.html', test=test, questions=questions, time_limit=sim['minutes'], is_demo=True,
                               is_free_plan=DEMO_SHOWS_ADS, demo_limit=DEMO_ANSWER_LIMIT)
    if mode == 'mix':
        rnd.shuffle(questions)
    return render_template('user/test.html', test=test, questions=public_questions(questions), shuffle=(mode == 'mix'), test_type=mode,
                           is_free_plan=DEMO_SHOWS_ADS, is_demo=True, demo_limit=DEMO_ANSWER_LIMIT)


@test_taking.route('/demo/test/<int:test_id>/answer', methods=['POST'])
def demo_answer(test_id):
    """The correct answer of the question that was just answered in the demo (setting "Correct answer": right after the choice)."""
    from app.services.geo_lang import visitor_ip
    from app.services.turnstile import client_ip
    test = Test.query.get_or_404(test_id)
    known = visitor_ip()
    if answers_blocked(known or client_ip(), shared=not known):
        return jsonify({'correct': None}), 429
    correct = correct_index(test, (request.get_json(silent=True) or {}).get('question_id'))
    return jsonify({'correct': correct}), 200 if correct is not None else 404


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
