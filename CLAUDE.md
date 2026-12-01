# Продължение на работа по maritime-tests — Промпт за нов чат

## КАК ДА ПОЛЗВАШ ТОЗИ ФАЙЛ


**Проект:** maritime-tests — Flask/SQLAlchemy/PostgreSQL/Tailwind SaaS за морски изпити (maradtest.com)
**Repo:** https://github.com/iamyordanbg/maritime-tests
**Production (main, merge-нат код):** https://web-production-ca6b6.up.railway.app
**Текущ работен PR (не е merge-нат):** #16 → preview: https://web-maritime-tests-pr-16.up.railway.app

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

**Railway PR gotcha:** редактиране на variable в СЪЩЕСТВУВАЩА PR среда не се прилага надеждно (референции "замръзват") — единствен фикс: затвори+преотвори PR-а.

---

## ТЕКУЩ СТАТУС

 **PR #16** 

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

## ЗАДАЧИ ЗА СЛЕД ПРЕХВЪРЛЯНЕТО НА САЙТА НА СОБСТВЕН ДОМЕЙН (maradtest.com)

**Оптимизация на зареждането на снимките към тестовете (R2)**

Проблем: снимките се зареждат със забавяне дори да са малки (само 3 снимки). Причина: сега се сервират от публичния адрес `pub-….r2.dev`, който Cloudflare дава само за тестване — няма кеширане през мрежата им и има ограничения за скорост.

Какво да се направи, когато `maradtest.com` е регистриран и добавен в Cloudflare (статус Active):
1. Cloudflare → R2 → bucket → Settings → **Custom Domains** → добави поддомейн, напр. `images.maradtest.com`.
2. В Railway (production, услуга `web`) смени само `R2_PUBLIC_URL` на `https://images.maradtest.com` и Deploy. Кодът не се пипа; в базата се пази само пътят (`tests/<id>/questions/<qid>.<fmt>`), затова вече качените снимки започват да се показват през новия адрес без ново качване.
3. Малка промяна в кода (по искане): `<link rel="preconnect">` към адреса на R2 в `test.html` / `simulator.html` / `result_review.html` и предварително зареждане на снимките в `test.js` (там е `loading="lazy"`; в `simulator.js` вече има `preloadImage`). Домейнът да не се hardcode-ва — взима се от конфигурацията (`R2_PUBLIC_URL`).
4. Провери: DevTools → Network → колоната Time на снимка (първо и второ зареждане), на телефон и десктоп.

**Снимки на новини/отзиви** (`app/utils/image_upload.py`) още се пишат на диска на сървъра (изчезват при нов деплой) — да се прехвърлят в R2 със същия домейн.

**Ключове и адреси при преместване на maradtest.com (напомняй при домейн миграцията)**

Тайните ключове НЕ се сменят само заради домейна — добавят се новите адреси там, където ключовете са вързани за адрес:
1. **Google OAuth** (Google Cloud → APIs & Services → Credentials → клиент „Maritime Tests Web“): добави `https://maradtest.com` в Authorised JavaScript origins и `https://maradtest.com/<callback пътя>` в Authorised redirect URIs. Старите адреси остават, докато сайтът работи и на двата.
2. **Cloudflare Turnstile** (widget `maritime-tests`, Invisible, site key започва с `0x4AAAAAADdfH`): добави `maradtest.com` в списъка с hostnames, иначе защитата от ботове ще дава грешка на новия адрес.
3. **Stripe**: смени webhook endpoint адреса на новия домейн (и в live режим, когато превключим от sandbox).
4. **Railway** (production, услуга `web`): `BASE_URL` → `https://maradtest.com`.
5. **Brevo**: ако изпращачът става `@maradtest.com`, добави и валидирай домейна (SPF/DKIM записи в Cloudflare DNS).
6. Провери на телефон и десктоп: вход с Google (инкогнито), регистрация с Turnstile и OTP имейл, плащане (sandbox).

---

## ОСТАВАЩА РАБОТА

**Фейсбук новини → сайта (автоматично от бизнес страницата)**

Решение, което чака потребителя: новината от Facebook да излиза в сайта **веднага**, или **с одобрение** от админа в админ панела? След отговора започва реализацията.

- Работи само с **Facebook страница (Page)**, не с личен профил (Meta не дава достъп до постове от личен профил).
- Потребителят прави приложението в Meta for Developers (тип Business), добавя разрешенията `pages_read_engagement` и `pages_read_user_content`, свързва страницата и генерира ключ за страницата. Claude му казва точните стъпки и точните имена на променливите за Railway (напр. `FB_PAGE_ID`, `FB_PAGE_TOKEN`). **Ключът никога не се пише в чата** — само в Railway.
- Не е потвърдено дали Meta изисква App Review / проверка на фирмата за собствена страница — проверява се при първата настройка. Преди кода — пак да се провери официалната документация на Meta (изискванията се променят).
- Какво прави кодът: периодично чете новите публикувани постове (филтрира `is_published`), създава новини с автор админа (аватар), копира снимките в R2 (адресите на снимките на Facebook изтичат; `full_picture` е най-много 720px — взима се по-голямата версия от `attachments`), не дублира (пази Facebook id на поста), не пипа вече съществуващите новини.
- Ще се тества реално едва когато има production среда и домейн; на PR 16 — само с тестови данни.

---

## СЕСИЯ 2026-11-28…30: ИМПОРТ НА ТЕСТОВЕ ОТ EXCEL (снимки, броячи, няколко листа) — всичко е в PR #16

**Цел на потребителя:** 100% парсване — НИ ЕДНА снимка да не се губи при качване на .xls/.xlsx; броячи в админ панела; файл с няколко листа да се качва лист по лист. Никога не merge-вай в main без изрична команда.

### Какво е направено (всичко в PR #16, CI зелено)
- **Парсер:** `parse_xls_colors(filepath, sheet=None)` в `app/routes/admin_tests_mgmt.py` (sheet = индекс на лист; без него — отвореният лист). Нов формат xlsx (ИЗОБРАЖЕНИЕ|QUESTION|ANSWER_n; удебелен = верен), стар xlsx (цвят/болд/CORRECT_ANSWER), стар xls (xlrd).
- **xls снимки** (`app/services/xls_images.py`): фигурите след първата се пазят в CONTINUE записи след OBJ — вече се четат всички (MPPSM 344, Master МППССМ 338, руски 275).
- **Прикачване на снимки** (`app/services/test_import_images.py`): `sheet_pictures`, `merge_pictures` (идентични = 1; различни на едно място се слепват в един lossless PNG), `attach_pictures` (снимка в колона на отговор = снимка на отговора; останалите — на най-близкия предхождащ въпрос), `unreadable_pictures`. Формати: `app/services/image_format.py` (JPEG/PNG без промяна; GIF/BMP/WEBP/TIFF → PNG).
- **R2 качване:** `app/utils/images.py` — 3 опита, списък на неуспелите въпроси, `images_failed` в отговора; предупреждение при `saved < expected`.
- **Броячи:** списък с тестове — „N questions | M images | Level“ (`app/services/test_image_counts.py`); карта за импорт — въпроси / снимки общо / във въпроси / в отговори още преди качване (`POST /admin/tests/preview`, `app/services/upload_preview.py`); JS `app/static/js/admin_tests.js`, CSS `.tt-filecount*` в `app/static/css/admin-pages.css`. Нула е реална нула (не hardcode).
- **Няколко листа** (`app/services/sheet_import.py`, `/tests/preview` връща `sheets`): картата показва ред за всеки лист (име, въпроси, снимки) с бутон „Import this sheet“ и най-долу „Import all sheets (N)“. Всеки лист = отделен тест с заглавие „<заглавие> - <лист>“ (заето → „(n)“ автоматично, без въпрос). Листове без въпроси се пропускат. Файл с един лист пази заглавието и стария duplicate-flow.
- Тестове: `tests/unit/test_image_format.py, test_r2_retry.py, test_upload_preview.py, test_all_pictures.py, test_xls_images.py, test_sheet_import.py`, `tests/integration/test_image_counter.py, test_upload_preview_route.py, test_upload_unreadable_pictures.py, test_multi_sheet_upload.py`. Пускай `python3 -I -m pytest tests -q` (НЕ голо `pytest` — събира app/routes/test_taking.py). Последно: 518 passed.

### Какво остава / чака потребителя
- **Merge на PR #16 в production** — само при изрична команда (образец: празен комит → CI зелено → `git push origin <sha>:refs/heads/main`). Production (main) още НЕ съдържа импортната работа от тази сесия след d8abb52.
- **След merge:** старите тестове, качени преди поправките (МППССМ-72, Master МППССМ, Водач руски), да се изтрият и качат наново (нов импорт хваща всички снимки). Production данните не са достъпни от sandbox-а (maradtest.com/Railway/R2 са блокирани; Turnstile не се заобикаля) — потребителят проверява новия брояч в админ панела.
- **Чакат „да“ от потребителя (не прави без изрично):** (1) MPPSM xlsx ред 327 „Какво значение има изображението?“ няма удебелен верен отговор → въпросът се пропуска (343/344) — потребителят да каже кой е верният; (2) подостряне (unsharp mask) на малките снимки — същият размер, преглед преди/след; (3) по-голям шрифт на заглавието на теста (11px срещу 16px на броячите); (4) векторни EMF схеми (Skipper Q143–147) — иска LibreOffice/Inkscape на сървъра или скрийншоти; (5) Skipper ниво (Management?).
- **Двуредови въпроси в Excel** (`app/services/row_blocks.py`, само .xls/.xlsx — PDF има свой четец): ако отговорите са слети вертикално (или няма линия на рамката в колоната на въпроса между два реда, реда няма отговори и таблицата е с рамка), вторият ред е ПРОДЪЛЖЕНИЕ — текстът се залепя към въпроса, снимките/кутийките му са на въпроса, непослетите клетки на продължението се добавят към отговора („а“ в две клетки = един отговор). Без нито един сигнал: един ред = един въпрос (както преди). Приложено в трите четеца (стар xlsx, xls, формат ИЗОБРАЖЕНИЕ|QUESTION). `joined_rows` = кои въпроси са залепени.
- **Списък с тестове (`/admin/tests`): ниво + тонаж** — редът на Deck и Engine е от един общ макрос `app/templates/admin/_test_level.html: level_tonnage` (нивото е СИНЬО и в двата списъка; жълтото е само за „има проблем“; след нивото — тонажът от `TONNAGES`, а без тонаж честно `N/A`). Тест: `tests/integration/test_tests_list_level_tonnage.py`.
- **Колона с номера на въпросите** (`app/services/number_column.py: numbered_layout`, само .xls/.xlsx, стар формат БЕЗ заглавие по колони): ако всяка непразна клетка в колона A (без първия ред, ако той е думи) е число („52“, „52.“, „52)“; най-малко 3), в колона B има текст при поне 80% от номерираните редове и след B има най-малко 2 колони — въпросът се чете от B, отговорите от C нататък, номерът в A не е нито въпрос, нито отговор. Редовете без номер в A (напр. „Signal flag … means“ със снимка) са пълноценни въпроси; двуредовите сред тях се слепват по правилото по-горе. Ред 1 е въпрос, когато номерът е вече в него (иначе думите в него са заглавие). Текст в A на ред с данни, по-малко от 3 номера, число в B или заглавие QUESTION/ANSWER = старото поведение (нищо не се променя). Приложено в стар xlsx и xls четеца; формат ИЗОБРАЖЕНИЕ|QUESTION не е засегнат. Тестове: `tests/unit/test_number_column.py`, `tests/integration/test_number_column_upload.py` (.xls няма фикстура — липсва xlwt; ползва същата функция).
- **Позиция на снимката = където реално се вижда** (`app/services/picture_position.py`, .xlsx вкл. EMF): редът на закачане често не е мястото на снимката (отстъп + различни височини на редове — F-3_BG: бяло-червеният флаг е закачен на реда „означава“ на предишния въпрос, но лежи върху следващия). Позицията се смята във вертикални пиксели (отстъп + височини на редовете, скрит ред = 0), блокът на въпроса е от реда му до следващия въпрос, снимката отива при блока с най-голямо застъпване; снимка, която се вижда върху въпроса, на който е закачена, не променя реда си (правилото „колона на отговор на реда на въпроса = снимка на отговора, иначе на въпроса“ е непроменено). **.xls още не е проверено** (там отместванията са в други единици, примерът F2-Cargo не се подчинява на спецификацията) — остава по реда на закачане; чака „да“.
- **Edit на всеки въпрос и отговор в редактора** (`/admin/tests/<id>/edit`): бутон „Edit“ отваря прозорец с текст (записва се със „Save changes“) и снимка — смяна, махане, **преместване** (отговор ↔ въпрос ↔ друг отговор; нужно, когато парсерът е сложил снимката на грешното място, напр. от PDF). Снимките се променят веднага на сървъра: `app/services/question_images.py` (`set_picture/remove_picture/move_picture`, флагът `has_image` в `questions_json` и редът в `TestImage`/R2 винаги в съгласие; R2 преместване = копиране към новия ключ, после триене на стария; при грешка нищо не се променя), HTTP в `app/routes/admin_test_pictures.py` (`POST …/questions/<qid>/picture`, `/picture/remove`, `/picture/move`; target = `q` или индекс на отговор), UI `app/static/js/admin_edit_item.js` + `app/static/css/admin-edit-item.css`. Заето място не се презаписва — първо се маха снимката там. Само за този тест (копията по ниво/тонаж са отделни тестове със свои снимки). **Известно:** смяна на снимка със същия формат пази същия R2 адрес (кеш 30 дни) — потребител, който вече е видял старата, може да я види до изтичане на кеша; в редактора се обновява веднага.
- **Демо: реклами, цвят на рекламите, копия на демо тест.** (1) Публичното демо `/demo/test/<id>` е БЕЗ реклами — константата `DEMO_SHOWS_ADS = False` в `app/routes/test_taking.py` (за връщане: `True`); Free план в `/simulator` и Test/Mix остава с реклами. (2) Рекламните карти (`#adInterstitial` в симулатора, `.ad-slot` в Test/Mix/Mistakes) взимат цвета на картата на въпроса за избраната тема (Dark/Light/Sepia/Ink) — `app/static/css/ad-theme.css` (зареден след `reading-theme.css`; цветовете са същите като на `#qBox`/`[id^="qbox_"]` там). (3) Копие, създадено от Edit при комбинирано ниво/тонаж (`apply_level_choice`, „500 GT or more + Up to 500 GT“), пази `is_demo` на теста — демо тест дава демо копия; вече съществуващ тест не се пипа (демото му се сменя от неговия Edit). Тест: `tests/integration/test_demo_ads_and_copies.py`.
- **Известия от прегледа на файл — по лист** (`app/static/js/admin_tests_notes.js`: `sheetNotes(листове)`, `paintNotes(елемент, известия)`): при файл с няколко листа всеки лист показва САМО своите известия (слети снимки, без верен отговор, по-малко отговори, двуредови, пропуснати редове, нечетими снимки) под своя ред, без имена на листове в текста; общото място под броячите е празно. При един лист известията са общи под броячите. Известията след качване вече са по тест (префикс със заглавието). ВСИЧКИ известия са жълти (един цвят `.tt-note-line`, без бели). Известието за слепени снимки (`merged_places` от `attach_pictures`) посочва КЪДЕ: „Question N (file row R): the question | answer b), K pictures“ — N е номерът на въпроса в приложението (както в Edit), R е редът във файла; така винаги се виждат и двата номера. Тестове: `tests/unit/test_sheet_notes_js.py` (node), `tests/unit/test_merged_places.py`.
- **Изтриване на цял въпрос** (`app/services/question_delete.py`, `POST /admin/tests/<id>/questions/<qid>/delete` в `admin_test_pictures.py`, бутон „Delete whole question“ само в Edit на въпроса): въпросът се маха напълно от `questions_json` (не остава празно място), със снимките му (въпрос + отговори, в базата и R2). Останалите въпроси пазят id-тата си (резултатите на потребителите са по id); „Question N“ в редактора се преномерира в DOM. `question_count`, `questions_at_upload`, `images_at_upload` се намаляват (ако не са `None`), за да няма фалшива разлика в броячите. Последният въпрос на теста не се трие.
- **Известие „по-малко отговори от обичайното“** (`question_review.few_answers`, `ParsedQuestions.few_answers`): обичайното = най-често срещаният брой отговори във файла (НЕ вписана цифра). Показва се в прегледа, след качването и в отговора на качването (`import_notes`/`saved_notes`: `no_correct`, `few_answers`, `joined_rows`). Ред без никакви отговори във формат ИЗОБРАЖЕНИЕ (не се качва) е с `id: null`. Картата и бутонът Correction броят само въпроси без верен отговор (по-малко отговори може да е нормално, напр. вярно/невярно).
- **Ред 1 = заглавие (старо правило на `first_data_row`):** във файл БЕЗ заглавен ред (напр. F-3_BG, ред 1 „Mooring device we call“ с отбелязан отговор) първият въпрос се губи мълчаливо. Чака „да“ от потребителя — предложение: ред 1 е данни, ако има отбелязан (цветен) отговор.
- **Известни архитектурни нарушения (не са пипани):** файлове >500 реда (base.js, library.js, sidebar.js, admin.py, user_sidebar.html, auth.py, simulator.js, library.css, admin_tests_mgmt.py ~480); празни package скелети; inline `onclick` в генерирания HTML на library.js/feed_index.js.
- Фейсбук новини и домейн миграция — виж по-горе в този файл (непроменени).

### Работни навици за тази област
- Преди commit: `git checkout app/static/demo_counter.json` (сървърът/тестовете го пипат).
- Локален сървър: `python3 -I scratchpad/serve.py` (порт 5056, admin@maritime.bg/admin123); Playwright с `NODE_PATH=$(npm root -g)`; тест на 320/390/768/1280.
- Чакане на CI: `timeout 100 bash -c 'until [ "$(gh run list --limit 2 --json status -q "[.[]|select(.status!=\"completed\")]|length")" = 0 ]; do sleep 5; done'`.
- След деплой старите страници в браузъра са кеширани → Ctrl+F5 (скрийншот без списък с листове = стар JS).
- Потребителят пише на български, понякога ядосан; иска кратки резултати, нито една непоискана промяна/файл; „само питам“ = само отговор.
