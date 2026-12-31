"""
app/utils/grants.py
=====================
Споделена логика за намиране на КОНКРЕТНИЯ grant (Gold или Basic/Plus),
покривал точно даден тест по времето на решаването му. Ползва се и от
admin.py (Last Results таблица), и от dashboard.py (собствена история
на потребителя) — за да няма дублиране и разминаване на логиката.
"""

from app.services.department_access import covered_ids, covers, is_door, quota_of, shown_ids


def grant_plan_label(grant):
    """
    Връща 'Custom' или 'Gold' за даден GoldGrant/PromoGrant запис.

    Централизирана версия на логика, преди дублирана на 5 места
    (app/models/user.py, app/routes/dashboard.py x2, app/routes/admin.py x2)
    - нарушение на Anti-duplication правилото (CLAUDE.md).
    Извлечена тук по правилото "бизнес логика → app/services|utils, не в
    routes" - класификацията на grant тип е бизнес логика, не HTTP handling.

    Правилото за разграничаване: PromoGrant записи винаги идват от Custom
    Promo активация (виж activate.py: GrantModel = PromoGrant if
    promo.is_custom else GoldGrant) - затова е достатъчно да проверим
    самия клас на grant-а, не нужно отделно да query-ваме PromoCode.is_custom.
    """
    from app.models.promo_grant import PromoGrant
    return 'Custom' if isinstance(grant, PromoGrant) else 'Gold'


def find_result_grant(r, now, gold_cache=None, plan_cache=None, promo_cache=None, free_cache=None):
    """
    Връща (is_active: bool, grant или None).
    gold_cache/plan_cache/promo_cache/free_cache — по избор, {user_id: [grants]}
    за преизползване между много резултати на един и същ потребител
    (избягва повторни заявки).

    БЪГ ФИКС: преди тук имаше СТРОГ приоритет по ТИП grant (Gold/Promo
    винаги проверявани и избирани ПРЕДИ Plan/Free), независимо коя дата е
    по-скорошна. Реален случай: потребител с СТАР Custom Promo grant,
    покриващ даден тест, после активира НОВ Basic план за СЪЩИЯ тест -
    новите резултати грешно се приписваха на стария Promo grant (защото
    Promo категорията се проверяваше първа и намираше match), вместо на
    реално активния, по-скорошен Basic grant. Резултат: грешен код в
    историята (стар Promo код вместо реалния Basic код) И грешна поредна
    номерация (продължаваше от стария grant, вместо да почне от -001 за
    новия).

    Сега: събираме ВСИЧКИ кандидати от четирите категории, избираме
    ЕДИНСТВЕНИЯ най-скорошен (по activated_at) измежду абсолютно всички -
    типът grant вече не влияе на приоритета, само реалната дата.

    ПЕРФОРМАНС БЪГ ФИКС (открит веднага след горната поправка): преди
    FreeSession заявката НИКОГА не се кешираше (нямаше free_cache
    параметър), защото старият silo-приоритет early-return-ваше веднага
    щом Gold/Promo/Plan match-нат - за платени потребители (по-голямата
    част от активните) FreeSession изобщо не се стигаше. След премахването
    на early-return-а (за да сравняваме всички категории заедно), СЪЩАТА
    FreeSession заявка тръгна да се изпълнява БЕЗ кеш при ВСЕКИ единствен
    резултат в цикъла (History, admin Last Results) - реален N+1 регрес,
    видим като забавено зареждане на страници. free_cache сега работи
    точно като другите 3 кеша.
    """
    from app.models.gold_grant import GoldGrant
    from app.models.promo_grant import PromoGrant
    from app.models.plan_grant import PlanGrant
    from app.models.free_session import FreeSession

    if gold_cache is not None:
        if r.user_id not in gold_cache:
            gold_cache[r.user_id] = GoldGrant.query.filter_by(user_id=r.user_id).all()
        gold_grants = gold_cache[r.user_id]
    else:
        gold_grants = GoldGrant.query.filter_by(user_id=r.user_id).all()

    matching_gold = [g for g in gold_grants
                      if covers(g, r.test_id) and g.activated_at and g.activated_at <= r.taken_at]

    # PromoGrant - ОТДЕЛЕН от GoldGrant (по изрично искане - Promo и Gold
    # са различни продукти, различни таблици, не споделена инфраструктура).
    if promo_cache is not None:
        if r.user_id not in promo_cache:
            promo_cache[r.user_id] = PromoGrant.query.filter_by(user_id=r.user_id).all()
        promo_grants = promo_cache[r.user_id]
    else:
        promo_grants = PromoGrant.query.filter_by(user_id=r.user_id).all()

    matching_promo = [g for g in promo_grants
                       if covers(g, r.test_id) and g.activated_at and g.activated_at <= r.taken_at]

    if plan_cache is not None:
        if r.user_id not in plan_cache:
            plan_cache[r.user_id] = PlanGrant.query.filter_by(user_id=r.user_id).all()
        plan_grants = plan_cache[r.user_id]
    else:
        plan_grants = PlanGrant.query.filter_by(user_id=r.user_id).all()

    matching_plan = [g for g in plan_grants
                      if covers(g, r.test_id) and g.activated_at and g.activated_at <= r.taken_at]

    # Free план - FreeSession си има собствен expires_at (виж модела),
    # третира се по СЪЩИЯ унифициран начин като Basic/Plus/Gold/Promo.
    if free_cache is not None:
        if r.user_id not in free_cache:
            free_cache[r.user_id] = FreeSession.query.filter_by(user_id=r.user_id).all()
        free_sessions = [g for g in free_cache[r.user_id] if g.test_id == r.test_id]
    else:
        free_sessions = FreeSession.query.filter_by(user_id=r.user_id, test_id=r.test_id).all()

    matching_free = [g for g in free_sessions if g.activated_at and g.activated_at <= r.taken_at]

    all_candidates = matching_gold + matching_promo + matching_plan + matching_free
    if not all_candidates:
        return False, None

    best = max(all_candidates, key=lambda g: g.activated_at)
    return best.expires_at > now, best


# Колко дни след изтичане на конкретния grant резултатът остава видим в
# историята на потребителя, преди да бъде окончателно скрит/изтрит.
HISTORY_GRACE_DAYS = 30

# Колко часа минимум между 2 последователни изпълнения на
# auto_delete_expired_results() - виж коментара в самата функция за
# причината (performance throttle).
AUTO_DELETE_THROTTLE_HOURS = 3
_auto_delete_last_run = None


def has_running_plan(user_id, now, *caches):
    """A paid plan of the user is active now: then nothing solved under his earlier plans leaves the history."""
    return any(g.expires_at > now for cache in caches for g in cache.get(user_id, []))


def result_visible(r, is_active, grant, now):
    """
    Дали даден резултат трябва да се показва в историята в момента.
    - Активен grant (Basic/Plus/Gold/Promo/Free - ВСИЧКИ еднакво) → винаги видим.
    - Изтекъл grant → видим само до HISTORY_GRACE_DAYS след expires_at.
      Важи ЕДНАКВО за всички типове план, без изключение (виж
      find_result_grant() - Free вече минава през FreeSession.expires_at,
      не отделен special-case тук).
    - Няма никакъв grant изобщо (стари/несигурни данни, отпреди тази
      логика е съществувала) → не пипаме, винаги видим.
    """
    if is_active:
        return True
    if grant:
        return (now - grant.expires_at).days < HISTORY_GRACE_DAYS

    return True


def auto_delete_expired_results(grace_days=HISTORY_GRACE_DAYS):
    """
    Автоматично трие резултати, чийто конкретен grant е изтекъл преди
    ПОВЕЧЕ ОТ grace_days дни. Вика се опортюнистично при зареждане на
    admin dashboard-а И на потребителска история/dashboard (няма отделен
    cron в тази среда).

    PERFORMANCE THROTTLE: тази функция сканира резултатите на ВСИЧКИ
    потребители в системата (не само текущия зареждащ страницата) - за
    ВСЕКИ различен потребител, чийто стар резултат попадне в проверката,
    се изпълняват 4 отделни заявки (Gold/Promo/Plan/Free grant-ове).
    Потвърдено с probe тест: 20 различни потребители с по 1 стар резултат
    -> 81 заявки, само за тази функция, при ВСЯКО зареждане на /history
    или /api/history - основната причина за прогресивно забавящо се
    зареждане с растежа на потребителската база. Затова тук вече се
    изпълнява истинската логика МАКСИМУМ веднъж на AUTO_DELETE_THROTTLE_HOURS
    часа (per worker процес) - на practика "почистването" не е спешно
    (резултатите така или иначе вече са извън grace периода си), затова
    изчакването с няколко часа е безопасно и без видима разлика за
    потребителя, но премахва тежестта от почти всяка заявка.
    """
    global _auto_delete_last_run
    from datetime import datetime, timedelta
    now = datetime.utcnow()
    if _auto_delete_last_run is not None and (now - _auto_delete_last_run) < timedelta(hours=AUTO_DELETE_THROTTLE_HOURS):
        return
    _auto_delete_last_run = now

    from app.extensions import db
    from app.models.result import TestResult

    cutoff_candidates = now - timedelta(days=grace_days)
    # Само резултати, взети достатъчно отдавна, за да е изобщо възможно
    # техният grace период вече да е минал — пести ненужна работа.
    candidates = TestResult.query.filter(TestResult.taken_at < cutoff_candidates).all()

    gold_cache, plan_cache, promo_cache, free_cache = {}, {}, {}, {}
    deleted = 0
    for r in candidates:
        # БЪГ ФИКС (производителност): find_result_grant() се викаше тук БЕЗ
        # free_cache - FreeSession заявката НЕ се кешираше, изпълнявана
        # некеширана за ВСЕКИ отделен резултат в цикъла (N+1), при това
        # върху ЦЯЛАТА TestResult таблица (всички потребители) - главна
        # причина за забавено зареждане на History/Dashboard (функцията се
        # вика при всяко зареждане, виж api_history/history route-ите).
        is_active, grant = find_result_grant(r, now, gold_cache, plan_cache, promo_cache, free_cache)
        if is_active:
            continue
        if grant and hasattr(grant, 'quota') and has_running_plan(r.user_id, now, gold_cache, plan_cache, promo_cache):
            continue
        if grant:
            if (now - grant.expires_at).days >= grace_days:
                db.session.delete(r)
                deleted += 1
            continue
        # Няма НИКАКЪВ grant (нито Gold/Plan/Promo, нито FreeSession) -
        # стари/несигурни данни отпреди тази логика е съществувала. Не
        # трием - винаги пазим, за да не изгубим нещо неволно.

    if deleted:
        db.session.commit()
    return deleted


def grant_test_usage(grant, user_id, test_ids=None):
    """{test_id: solved under this grant}: every test of a Gold/Custom code has its OWN counter (the code's quota is the limit of each test)."""
    from app.services.all_mistakes import quota_used
    return {tid: quota_used(user_id, [tid], grant.activated_at) for tid in (test_ids if test_ids is not None else shown_ids(grant))}


def grant_real_used(grant, user_id, test_id=None):
    """
    Реален брой решени тестове за дадения grant — броени ДИРЕКТНО от
    TestResult записите (същия начин, по който dashboard.py изчислява
    показания на картата брояч "X/Y"), НЕ от съхраненото grant.tests_used
    поле. Полето може да се разсинхронизира с реалността (пропуснат
    increment, стар код, ръчна admin промяна и т.н.) — затова единственият
    надежден източник на истина е самата TestResult таблица, същата, която
    вижда потребителят на екрана си.

    GoldGrant: брои само тестовете от собствения test_ids списък (Gold
    дава достъп до КУРИРАН набор тестове по департамент/ниво, избрани при
    активация на кода).

    PlanGrant (Basic/Plus): брои само решенията на КОНКРЕТНО избрания
    library_test_id тест (клиентът избира 1 тест от цялата библиотека
    през Library, но лимитът важи само за него — не за всички тестове
    едновременно). Ако все още няма избран тест (library_test_id=None),
    връща 0 (нищо не е решено под този grant все още).
    """
    from app.services.all_mistakes import quota_used

    test_ids = covered_ids(grant)
    if not test_ids:
        return 0
    if test_id is not None and test_id in test_ids:      # the counter of one test of the grant
        test_ids = [test_id]
    return quota_used(user_id, test_ids, grant.activated_at)


def find_active_grant_for_test(user, test_id, now=None, accept=None):
    """
    Намира АКТИВНИЯ Gold/PlanGrant, който в момента покрива test_id за дадения
    потребител (за разлика от find_result_grant, който гледа кой grant е
    покривал резултат В МИНАЛОТО по taken_at). Ползва се за проверка дали
    потребителят все още има оставащ лимит ПРЕДИ да зареди/реши тест.

    ВАЖНО: търси ЕДНОВРЕМЕННО в GoldGrant И PlanGrant, независимо от
    user.plan полето — потребител може да държи Gold И Basic И Plus grants
    ИСТОВРЕМЕННО (всяка покупка е автономна карта, виж app/services/plans.py),
    user.plan е само легаси поле (отразява последно-изтичащия grant, НЕ
    списъка от активни grants). Клонове по user.plan тук биха пропуснали
    grant-а, който реално покрива test_id, ако той е от "другия" тип спрямо
    каквото user.plan случайно казва в момента.

    GoldGrant покрива само test_id-та от собствения си списък. PlanGrant
    (Basic/Plus) покрива САМО конкретния library_test_id, избран от
    клиента през Library — 1 тест наведнъж на grant, не цялата библиотека
    едновременно (клиентът може да избере КОЙ ДА Е тест от библиотеката,
    но само 1 активен избор наведнъж; вижте claim_waiting_grant_for_test
    за преизбиране, когато лимитът е изчерпан).

    Ако НЯКОЛКО активни grant-а покриват същия test_id — връща ПЪРВИЯ С
    ОСТАВАЩ КАПАЦИТЕТ (по РЕАЛНО преброени резултати, виж grant_real_used),
    не просто първия по ред от заявката. Само ако ВСИЧКИ покриващи grant-ове
    са изчерпани, връща (произволен) от тях — за коректно съобщение
    "лимитът е изчерпан".

    Връща grant обект или None (напр. free план или тест извън
    всеки grant).
    """
    from datetime import datetime
    now = now or datetime.utcnow()

    from app.models.gold_grant import GoldGrant
    from app.models.promo_grant import PromoGrant
    from app.models.plan_grant import PlanGrant

    gold_grants = (GoldGrant.query
                   .filter(GoldGrant.user_id == user.id, GoldGrant.expires_at > now)
                   .all())
    # PromoGrant - ОТДЕЛЕН от GoldGrant (по изрично искане), но трябва да
    # покрива достъпа СЪЩО толкова надеждно - без това, Promo потребител
    # би бил ЗАКЛЮЧЕН от собствения си купен тест (find_active_grant_for_test
    # връща None -> test_access_lock() го третира като "няма grant" ->
    # LOCKED, дори да е платил и активирал успешно).
    promo_grants = (PromoGrant.query
                    .filter(PromoGrant.user_id == user.id, PromoGrant.expires_at > now)
                    .all())
    plan_grants = (PlanGrant.query
                   .filter(PlanGrant.user_id == user.id, PlanGrant.expires_at > now)
                   .all())

    matches = [g for g in gold_grants + promo_grants + plan_grants if covers(g, test_id)]
    if accept:                      # only the grants with a given property (e.g. offline access)
        matches = [g for g in matches if accept(g)]

    if not matches:
        return None

    for g in matches:
        if grant_real_used(g, user.id, test_id) < quota_of(g):
            return g
    return matches[0]


def grant_quota_exceeded(grant, user_id, test_id=None):
    """
    Дали дадения grant е изчерпал напълно лимита си от тестове — ползва
    РЕАЛНО преброени TestResult записи (grant_real_used), не съхраненото
    tests_used поле, за да съвпада на 100% с брояча, който потребителят
    вижда на картата в dashboard-а.
    """
    if not grant:
        return False
    return grant_real_used(grant, user_id, test_id) >= quota_of(grant)


def find_any_grant_ever_for_test(user, test_id):
    """
    Намира КОЙТО И ДА Е Gold/PlanGrant на потребителя, покривал test_id -
    БЕЗ филтър по expires_at (за разлика от find_active_grant_for_test).
    Търси в ОБЕ таблици. GoldGrant — само ако test_id е в собствения му
    списък. PlanGrant — само ако library_test_id съвпада с test_id.
    Ползва се само за да различим "имало е покриващ grant, но е ИЗТЕКЪЛ по
    време" от "този тест никога не е бил в обхвата на никой негов план"
    (последното се управлява от друга логика — user_can_access_test).
    """
    from app.models.gold_grant import GoldGrant
    from app.models.plan_grant import PlanGrant

    gold_grants = GoldGrant.query.filter_by(user_id=user.id).all()
    plan_grants = PlanGrant.query.filter_by(user_id=user.id).all()

    matches = [g for g in gold_grants + plan_grants if covers(g, test_id)]
    return matches[0] if matches else None


# ---------------------------------------------------------------------------
# ЗАКОНЪТ: два брояча контролират достъпа до решаване на тест — ОСТАВАЩИ
# ТЕСТОВЕ и ОСТАВАЩО ВРЕМЕ. Ако КОЙТО И ДА Е от двата стигне 0 — СТОП.
# Кодът никога не позволява зареждане на нов тест, независимо от функцията
# (TEST/MIX/MISTAKES/SIM) и независимо от плана (Basic/Plus/Gold), докато
# абонаментът не бъде подновен или ъпгрейднат. Тази функция е ЕДИНСТВЕНАТА
# точка, която прилага закона — всеки route/каунтър го вика оттук, не
# преизобретява собствена версия на проверката.
# ---------------------------------------------------------------------------

def claim_waiting_grant_for_test(user, test_id, now=None):
    """
    Ако потребителят има свободен (чакащ избор на тест) PlanGrant — активен,
    неизтекъл, с library_test_id все още None (напр. току-що закупен нов
    Basic/Plus план) — обвързва го с test_id и връща grant-а. Иначе None.

    Само за PlanGrant (Basic/Plus) — Gold работи различно (test_ids се
    задават наведнъж при активация на кода, няма аналогично "чакащо" поле).

    Ползва се от test_access_lock(), за да не блокира достъпа до тест, който
    вече е бил избран от СТАР (изчерпан/изтекъл) grant, докато потребителят
    има съвсем свободен нов grant, който просто никога не е бил обвързан —
    UI-то показва такъв тест като "вече избран" (dropdown "Open"), затова
    никога не минава през /library/select, за да завърже новия grant.
    """
    from datetime import datetime
    from app.extensions import db
    from app.models.plan_grant import PlanGrant

    now = now or datetime.utcnow()
    waiting_grant = (PlanGrant.query
                      .filter(PlanGrant.user_id == user.id,
                              PlanGrant.expires_at > now,
                              PlanGrant.by_department.is_(False),          # the new plans ask first (their department stays for the whole plan)
                              PlanGrant.library_test_id.is_(None))
                      .order_by(PlanGrant.activated_at.asc())
                      .first())
    if not waiting_grant:
        return None
    if grant_real_used(waiting_grant, user.id) >= waiting_grant.quota:
        return None  # изчерпан е — не го "claim-вай", остави да падне към LOCKED

    waiting_grant.library_test_id = test_id
    waiting_grant.library_selected_at = now
    db.session.commit()
    return waiting_grant


def test_access_lock(user, test_id, now=None):
    """
    Единна проверка дали достъпът до test_id трябва да е ЗАКЛЮЧЕН:
    - Оставащо ВРЕМЕ = 0 (всички grant-ове, покривали този тест, вече са
      изтекли по expires_at) → LOCKED.
    - Оставащи ТЕСТОВЕ = 0 (активният, неизтекъл grant е изчерпал реалния
      си лимит) → LOCKED.
    - ИЗКЛЮЧЕНИЕ: ако няма покриващ grant с капацитет, но потребителят има
      СЪВСЕМ СВОБОДЕН (чакащ избор) PlanGrant — автоматично се обвързва с
      този test_id (виж claim_waiting_grant_for_test) и достъпът НЕ се
      заключва. Това пресъздава очакваното поведение: с наличен нов/платен
      план потребителят може да зареди кой да е тест (освен demo), дори
      ако UI-то вече го показва като "избран" от друг, изчерпан grant.

    Прилага се еднакво за Gold/Basic/Plus — НЕ гейтва по user.plan полето
    (доказано ненадеждно/легаси, виж find_active_grant_for_test), а по
    реалното наличие на GoldGrant/PlanGrant записи, покриващи ИМЕННО този
    test_id. Admin винаги минава с LOCKED=False. Потребител без НИКАКЪВ
    grant (нито активен, нито изтекъл) за този test_id — чист free план
    сценарий, управляван от отделната library-window логика, не тук.

    Връща (locked: bool, active_grant или None). active_grant е неизтеклия
    grant (ако има такъв) — ползва се после за increment на legacy tests_used
    полето при submit.
    """
    from datetime import datetime
    if not user or getattr(user, 'is_admin', False):
        return False, None

    now = now or datetime.utcnow()
    active_grant = find_active_grant_for_test(user, test_id, now)
    if active_grant and not grant_quota_exceeded(active_grant, user.id, test_id):
        return False, active_grant  # има покриващ grant С капацитет — директен достъп

    # Или няма никакъв покриващ grant, или намереният е ИЗЧЕРПАН — преди да
    # заключим, провери дали има СЪВСЕМ СВОБОДЕН нов grant, който просто
    # чака да бъде обвързан с този тест.
    claimed = claim_waiting_grant_for_test(user, test_id, now)
    if claimed:
        return False, claimed

    if active_grant:
        return True, active_grant  # изчерпан е и няма свободен grant да го спаси

    # test_id не съвпада с НИТО ЕДИН от активните (неизтекли) grant-ове на
    # потребителя в момента. Две причини за това:
    # (1) Потребителят ИМА активен grant, но той сочи КЪМ ДРУГ тест (или е
    #     преизбрал нанякъде другаде) — този test_id просто не е текущият
    #     му избор -> LOCKED, трябва да го избере през Library, ако иска.
    # (2) Потребителят НЯМА никакъв активен grant в момента — или защото
    #     никога не е имал (чист free план — не пипаме, друга логика), или
    #     защото ВСИЧКИ негови grant-ове са изтекли по ВРЕМЕ -> LOCKED.
    from app.models.gold_grant import GoldGrant
    from app.models.plan_grant import PlanGrant

    has_any_active_grant = (
        GoldGrant.query.filter(GoldGrant.user_id == user.id, GoldGrant.expires_at > now).count() > 0
        or PlanGrant.query.filter(PlanGrant.user_id == user.id, PlanGrant.expires_at > now).count() > 0
    )
    if has_any_active_grant:
        return True, None  # има активен план, но не за ТОЗИ тест — LOCKED

    has_ever_had_any_grant = (
        GoldGrant.query.filter_by(user_id=user.id).count() > 0
        or PlanGrant.query.filter_by(user_id=user.id).count() > 0
    )
    return has_ever_had_any_grant, None


def code_picks_left(grant):
    """How many more tests the code of this Gold/Custom grant still allows the account to choose (0 = all picked, or not a code grant)."""
    if is_door(grant):          # opens a whole department, nothing to pick
        return 0
    from app.models.promo import PromoCode
    from app.services.plans import promo_topics_allowed
    picked = len(grant.test_id_list())
    promo = PromoCode.query.filter_by(code=grant.promo_code).first() if grant.promo_code else None
    if not promo:
        return 0 if picked else 1
    return max(0, max(1, promo_topics_allowed(promo)) - picked)


def waiting_code_grants(user_id, now):
    """Active Gold/Custom-promo grants that still have tests to choose - none yet, or fewer than the code allows (newest first):
    each keeps an empty card on the dashboard that asks for the next test, and the Library gives the next picked test to the newest of them."""
    from app.utils.grant_cache import fetch_all_grants
    gold, promo, _plan = fetch_all_grants(user_id)
    waiting = [g for g in gold + promo if g.expires_at > now and code_picks_left(g) > 0]
    return sorted(waiting, key=lambda g: g.activated_at, reverse=True)


def user_has_used_code(user_id, code):
    """One promo code can be activated by one account only once (ever): True if the user already has a Gold/Custom grant made from it."""
    if not code:
        return False
    from app.models.gold_grant import GoldGrant
    from app.models.promo_grant import PromoGrant
    return any(M.query.filter_by(user_id=user_id, promo_code=code).first() is not None for M in (GoldGrant, PromoGrant))
