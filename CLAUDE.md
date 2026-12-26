# Продължение на работа по maritime-tests — Промпт за нов чат

## КАК ДА ПОЛЗВАШ ТОЗИ ФАЙЛ


**Проект:** maritime-tests — Flask/SQLAlchemy/PostgreSQL/Tailwind SaaS за морски изпити (maradtest.com)
**Repo:** https://github.com/iamyordanbg/maritime-tests
**Production (main, merge-нат код):** https://web-production-ca6b6.up.railway.app
**Текущи работни PR (не са merge-нати):** #20 → preview: https://web-maritime-tests-pr-20.up.railway.app ; #21 → preview: https://web-maritime-tests-pr-21.up.railway.app

---

## АРХИТЕКТУРНИ ПРАВИЛА (задължителни, без изключения)

1. **JS → `app/static/js/`**, зареден с `<script src>`. Никога inline логика в `.html`.
   - **Събития:** никакви `onclick=`/`oninput=`/… атрибути. Ползва се `data-on-<event>='[["fn","arg"]]'`, изпълнявано от `app/static/js/ui-actions.js` (формат и токени — в коментара на файла). Jinja стойности се подават през `data-*` атрибути и токените `$data:key` / `$num:key`. Smoke тестът пада при inline `on*=`, `<style>` блок или inline скрипт, който не е чисто `window.X = …` инжекция.
2. **CSS → `app/static/css/`**, зареден с `<link rel="stylesheet">`. Никога нов `<style>` блок в `.html`. HTML файловете само **викат** JS/CSS, никога не ги **съдържат** — изключение само малки Jinja data-инжекции (`window.X = {{...}}`) и наистина еднократни (1 файл) inline стилове.
3. **Anti-duplication:** щом блок код/стил се появи на 2-ри файл → спри, extract-вай в общ модул. Не чакай 3-ти дублат. (Урок от сесия: 3 копия на Reading Settings логика + дублирани CSS теми доведоха до едни и същи бъгове, поправяни поотделно.)
4. **Бизнес логика → `app/services/`**, **DB → `app/models/`**, **Routing → `app/routes/`** (само HTTP handling), **Права → `app/permissions/`**.
5. **Макс 500-800 реда/файл** — сигнал за смесени отговорности.
6. **Винаги реален тест** (Jinja parse + `node --check` + функционален end-to-end), не само syntax проверка, преди "готово".
7. **Директорията на файла винаги се изписва** преди промяна която се прелага..
8. **Никакви hardcode-нати fallback стойности** (`|| 30`, `'No restriction'`, `|| 1` и т.н.) без изрично одобрение от потребителя. Ако поле няма стойност/не е приложимо — показва се честно `"N/A"` или подобно, никога измислена стойност по подразбиране, която може да заблуди (напр. Plan details попъп показваше `"30 days"`/`"No restriction"` за Basic/Plus планове, за които тези концепции изобщо не важат — създаваше грешно впечатление, че настройката реално се прилага). Единствен източник на истина за конфигурационни стойности на стандартни планове е `app/services/plans.py: PLANS` — никога hardcode другаде.
9. **Responsive layout за всички устройства** — всяка промяна (UI, текст, имейл, админ, landing) трябва да работи и да изглежда добре еднакво на телефон, таблет, лаптоп и десктоп, независимо от приемника. Позиционирането е интелигентно спрямо размера на екрана (flex/grid, `max-width`, медия заявки в CSS файловете — не фиксирани размери). Преди "готово" — функционален браузърен тест най-малко на 390px (телефон) и 1280px (десктоп); при промяна в оформлението и на 320px и 768px. Без хоризонтален скрол, без излизане на елементи извън контейнера им, тап цели поне ~36px.
10. **Бележките са в `notes.md`, не в `CLAUDE.md`.** Описания на направеното, чакащи решения, задачи за домейн миграцията и описания на функции се записват и четат от `notes.md` (чете се само когато работата го изисква). В `CLAUDE.md` остават само правила и работни навици — нови бележки там не се добавят.
11. **Responsive Design за всички видове приемници е задължителен.** Гоним го при всяка промяна — телефон (320–430px), таблет, лаптоп, десктоп; не само „да не излиза скрол“, а оформлението да е удобно и пропорционално на всеки размер (виж и т. 9).
12. **Типография и попъпи — един стил.** Ползваме **не повече от 3 размера шрифт: 28px (заглавие, големи цифри), 16px (основен текст, бутони), 14px (дребен текст) — нищо под 14px** (бележки, подсказки, етикети също са поне 14px) и **един дизайн на попъп** в приложението — споделеният `.auth-overlay` + `.auth-panel narrow center` + `.dn-icon` (като `maintenanceModal`, `#landingNoticeModal`, `#amUnlockModal`). Нов попъп се прави с този шаблон. Изключение — само когато потребителят изрично е поискал различен дизайн.

13. **Рекламите са само за Free плана и никога не изкарват потребителя от теста.** Рекламата (`js/upgrade-ad.js`, показва се само при `is_free_plan` — не за платени, не за админ, не за демото) е с бутон, който винаги отваря страницата с абонаменти (`billing.plans`) в **нова страница/таб** (`target="_blank" rel="noopener"`). Никога `location.href`/линк в същия таб — решаваният тест не бива да се губи. Същото важи за всяка нова реклама или CTA към абонамент, вътре в тест или симулатор.
14. **Източник на истина за въпроси: PDF на U.S.C.G. Merchant Marine Exam.** Когато един и същ въпрос е в HTML (SeaSources) и в официалния PDF на U.S.C.G. Merchant Marine Exam и отговорите, вариантите или текстът се разминават — взема се винаги версията от PDF-а, без изключение и без да се пазят двата варианта. HTML се ползва само за въпроси, които ги няма в PDF-ите. Разминаванията се докладват на потребителя в края (кой въпрос, какво е в HTML, какво е в PDF).
15. **Диаграми и снимки — никакъв воден знак.** Нито един воден знак (SeaSources.net или друг), нито бледа следа от него, не се допуска в диаграма, снимка или таблица, която качваме. Първо се търси чист оригинал (вградените илюстрации в официалните PDF-и нямат воден знак). Ако чист оригинал няма, знакът се изрязва/реконструира, докато не изчезне напълно — все едно никога не го е имало. Проверка: преглед на всяка карта в пълен размер (не само умалена). Карта с видим остатък от знак не се слага във файл; ако не се получава чисто, въпросът се докладва и не се включва.

---

## ЦЕЛЕВО ДЪРВО НА ПРОЕКТА

```
maritime-tests/
├── app/
│   ├── __init__.py
│   ├── extensions.py
│   │
│   ├── models/
│   │   ├── user.py
│   │   ├── test.py
│   │   ├── result.py
│   │   ├── ticket.py
│   │   ├── promo.py
│   │   ├── gold_grant.py
│   │   ├── promo_grant.py
│   │   ├── plan_grant.py
│   │   ├── free_session.py
│   │   ├── signal.py
│   │   └── snapshot.py
│   │
│   ├── routes/
│   │   ├── auth.py
│   │   ├── dashboard.py
│   │   ├── admin.py
│   │   ├── tests.py
│   │   ├── activate.py
│   │   ├── feed.py
│   │   └── billing.py
│   │
│   ├── services/
│   │   ├── email.py
│   │   ├── billing.py
│   │   ├── plans.py
│   │   ├── cache.py
│   │   ├── stripe.py
│   │   └── notifications.py
│   │
│   ├── utils/
│   │   ├── grants.py
│   │   ├── grant_cache.py
│   │   └── codes.py
│   │
│   ├── permissions/
│   │   ├── roles.py
│   │   ├── permissions.py
│   │   └── decorators.py
│   │
│   ├── static/
│   │   ├── css/
│   │   │   ├── output.css          (компилиран Tailwind, автоматично генериран, не пипай ръчно)
│   │   │   └── reading-theme.css   (Dark/Light/Sepia/Ink теми, споделен)
│   │   ├── js/
│   │   │   ├── sidebar.js
│   │   │   ├── base.js
│   │   │   ├── library.js
│   │   │   ├── simulator.js
│   │   │   ├── test.js
│   │   │   ├── dashboard.js         (dashboard.html: greeting, news widget, quota modal)
│   │   │   ├── settings.js          (settings.html: парола, профил, delete-account)
│   │   │   ├── result_review.js
│   │   │   └── reading-prefs.js    (споделена Reading Settings логика)
│   │   └── img/
│   │
│   └── templates/
│       ├── layouts/
│       │   ├── base.html
│       │   ├── user_sidebar.html
│       │   └── admin_sidebar.html
│       ├── user/
│       │   ├── dashboard.html
│       │   ├── library.html
│       │   ├── settings.html
│       │   ├── history.html
│       │   ├── simulator.html
│       │   ├── test.html
│       │   └── result_review.html
│       ├── admin/
│       │   ├── users.html
│       │   ├── tests.html
│       │   ├── dashboard.html
│       │   ├── signals.html
│       │   ├── support.html
│       │   └── promos.html
│       └── auth/
│           ├── login.html
│           ├── register.html
│           └── reset.html
│
├── tests/
│   ├── unit/
│   └── conftest.py
│
├── .github/workflows/ci.yml
├── config.py
├── run.py
└── requirements.txt
```

**Скелети без реален код** да се ориверят и да не се държат, ако има такива да се предупреди!

---

## CI/CD WORKFLOW

```
1. Claude създава branch → прави промени → тества локално (pytest + syntax)
2. Push → PR (GitHub API) → CI (.github/workflows/ci.yml, 55+ pytest теста)
3. Railway PR Environment автоматично прави live preview
4. Claude СПИРА тук — казва "PR готов, CI зелено, preview линк"
5. ПОТРЕБИТЕЛЯТ решава кога да merge-не , а не claude!!!!
```

**КРИТИЧНО:** Claude **никога** не merge-ва сам, без изрична команда. GitHub token има `repo` scope, **няма** `workflow` scope — промени в `.github/workflows/*.yml` изискват ръчно качване от потребителя.

**ПР средата ВИНАГИ остава отворена (задължително, без изключения):** когато потребителят поиска „мерж в продакшан до празния комит", процедурата е винаги една и съща:
1. Празният комит е последният комит на `preview/pr-env` и CI е зелен и за двата workflow-а.
2. В продакшан (`main`) се пуска комитът **ПРЕДИ** празния: `P=$(git rev-parse HEAD~1)` → `git merge-base --is-ancestor origin/main $P` → `git push origin $P:refs/heads/main`. **Никога** самия върховен комит на клона (`HEAD`) — тогава GitHub маркира ПР-а за слят и го затваря, а Railway трие средата му.
3. След мержа проверка: `gh api repos/iamyordanbg/maritime-tests/pulls/<номер> -q .state` трябва да е `open`. Ако не е — веднага докладвай, не отваряй нов ПР сам.
Нов ПР се отваря само по изрична команда.

**Railway PR gotcha:** редактиране на variable в СЪЩЕСТВУВАЩА PR среда не се прилага надеждно (референции "замръзват") — единствен фикс: затвори+преотвори PR-а.

---

## ТЕКУЩ СТАТУС

 **PR #20 и PR #21** 

**Известни архитектурни нарушения (все още непоправени):**

**PromoGrant е отделен от GoldGrant** 



**⚠️ Tailwind CSS е предварително компилиран** (`output.css`), не runtime JIT — нов utility клас без прецедент в кода **тихо не работи** визуално, без грешка. Провери преди употреба: `grep -o '\.CLASS-NAME{[^}]*}' app/static/css/output.css` (escape-вай `/` като `\/`). Ако няма резултат → ползвай inline `style="..."` вместо Tailwind клас.



**TESTING_MODE = False** в `app/services/plans.py` (изключен на 2026-11-28 по изрично потвърждение, подготовка за launch). При True съкращава плановете за тестване (1 ден, 15 теста) — на production никога да не се връща на True. Не променяй без потвърждение.

**Тестови credentials:** `test@maritime.bg`/`test123`, `admin@maritime.bg`/`admin123`.

---

## MARADTEST AUDIT CHECKLIST — категории

**Група А (директно изпълними):** Грешки в кода, Мъртъв код, Jinja архитектура, Конзистентност, Database Audit, Auth/Authorization, API Audit, SaaS Logic, Exam Engine, Production Readiness

**Група Б (частично):** Сигурност (код-ниво да, penetration test не), Производителност, Mobile/Responsive, Lighthouse

**Група В (извън обхват):** SEO (архитектурата да е SEO-friendly by design — Е изпълнимо), Accessibility, Browser Compatibility, Logging/Monitoring, GDPR, Business/UX



---

## ТОН И РАБОТЕН СТИЛ
- Потребителят е технически, но не е разработчик — обяснявай просто, стъпка по стъпка.
- Винаги реален тест преди "готово".
- При фрустрация — признавай грешки директно, продължавай напред без излишни извинения.
- При неяснота — задавай конкретни, затворени въпроси.

---

---

## РАБОТНИ НАВИЦИ
- Локален сървър: `python3 -I scratchpad/serve.py` (порт 5056, admin@maritime.bg/admin123); Playwright с `NODE_PATH=$(npm root -g)`; тест на 320/390/768/1280.
- Чакане на CI: `timeout 100 bash -c 'until [ "$(gh run list --limit 2 --json status -q "[.[]|select(.status!=\"completed\")]|length")" = 0 ]; do sleep 5; done'`.
- След деплой старите страници в браузъра са кеширани → Ctrl+F5 (скрийншот без списък с листове = стар JS).
- Потребителят пише на български, понякога ядосан; иска кратки резултати, нито една непоискана промяна/файл; „само питам“ = само отговор.
