"""Landing: радар + телефон с изглед от дашборда и слоган между „How it works“ и плановете."""
import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]


@pytest.fixture
def html(client):
    res = client.get('/')
    assert res.status_code == 200
    return res.get_data(as_text=True)


def test_radar_section_sits_between_how_it_works_and_plans(html):
    how, radar, plans = html.index('id="how"'), html.index('id="radar"'), html.index('id="plans"')
    assert how < radar < plans


def test_preview_is_decorative_inert_and_not_interactive(html):
    block = html.split('class="radar-flow"')[1].split('id="bridge"')[0]
    assert 'data-radar' in block and 'aria-hidden="true" inert' in block
    for bad in (' onclick=', ' href=', '<script', '<style', '<form', '<input', '<button'):
        assert bad not in block, bad
    for text in ('Обявени са датите на изпитната сесия', 'Завършени тестове', 'Навигация и навигационна вахта', 'Грешки', 'Тестове МА — с теб на'):
        assert text in block
    assert block.count('lp-nav-i') >= 5          # долна навигация като на телефонния дашборд


def test_assets_are_loaded_and_exist(html):
    for asset in ('css/landing-radar.css', 'js/radar-bg.js'):
        assert asset in html
        assert (ROOT / 'app/static' / asset).exists()


@pytest.mark.skipif(shutil.which('node') is None, reason='node не е наличен')
def test_radar_script_is_valid_js_and_respects_motion_and_visibility():
    js = ROOT / 'app/static/js/radar-bg.js'
    subprocess.run(['node', '--check', str(js)], check=True)
    src = js.read_text(encoding='utf-8')
    assert 'prefers-reduced-motion' in src and 'IntersectionObserver' in src and 'visibilitychange' in src


def test_section_is_full_screen_height_and_radar_is_wide():
    css = (ROOT / 'app/static/css/landing-radar.css').read_text(encoding='utf-8')
    assert 'height: 100svh' in css and 'height: 100vh' in css
    assert '.radar-canvas { position: absolute; left: 0; top: calc(0px - var(--up)); width: 100%' in css


def test_bridge_photo_section_sits_between_radar_and_plans(html):
    radar, bridge, plans = html.index('id="radar"'), html.index('id="bridge"'), html.index('id="plans"')
    assert radar < bridge < plans
    block = html.split('id="bridge"')[1].split('id="plans"')[0]
    assert 'bridge-watch.jpg' in block and 'maradtest.com' in block and 'бурята' in block
    for bad in (' onclick=', '<script', '<style', ' style='):
        assert bad not in block, bad
    assert (ROOT / 'app/static/img/bridge-watch.jpg').exists()
    assert 'height: 85svh' in (ROOT / 'app/static/css/landing-bridge.css').read_text()


def test_radar_info_boxes_script_is_loaded_before_radar(html):
    assert html.index('js/radar-ships.js') < html.index('js/radar-bg.js')
    ships = (ROOT / 'app/static/js/radar-ships.js').read_text()
    bg = (ROOT / 'app/static/js/radar-bg.js').read_text()
    assert 'window.RadarShips' in ships and 'MAX_LABELS = 2' in bg
    for field in ('LOA', 'BEAM', 'DRAFT', 'kW', 'SOG'):
        assert field in bg
    if shutil.which('node'):
        for f in ('radar-ships.js', 'radar-bg.js'):
            assert subprocess.run(['node', '--check', str(ROOT / 'app/static/js' / f)]).returncode == 0


def test_modes_section_sits_between_radar_and_bridge(html):
    radar, modes, bridge, plans = (html.index(f'id="{i}"') for i in ('radar', 'modes', 'bridge', 'plans'))
    assert radar < modes < bridge < plans
    block = html.split('id="modes"')[1].split('id="bridge"')[0]
    assert block.count('modes-card') == 4 and 'lighthouse-clean.jpg' in block
    for bad in (' onclick=', '<script', '<style', ' style=', 'Simulator ·', 'Mix ·'):
        assert bad not in block, bad
    for f in ('mode-1-light', 'mode-2-ink', 'mode-3-dark', 'mode-4-sepia'):
        assert f + '.jpg' in block and (ROOT / 'app/static/img' / (f + '.jpg')).exists()
    css = (ROOT / 'app/static/css/landing-modes.css').read_text()
    assert 'min-height: 180svh' in css and '-0.4' in css      # 180% of the screen height, 40% overlap


def test_demo_has_no_waving_flag(client):
    html = client.get('/demo').get_data(as_text=True)
    assert 'dept-flag' not in html                       # the flag was replaced by the static administration badge
    assert 'dept-country"' not in html
    assert 'Questions from the Bulgarian Maritime Administration for engine command staff' in html
    assert 'dept-country.css' in html
    assert 'style=' not in html.split('id="libFlow"')[1].split('id="deptSelect"')[0]


def test_demo_deck_header_names_the_bulgarian_administration(client):
    html = client.get('/demo').get_data(as_text=True)
    assert 'Questions from the Bulgarian Maritime Administration for deck command staff' in html
    assert 'Deck Department' not in html


def test_demo_dept_titles_have_phone_short_form(client):
    html = client.get('/demo').get_data(as_text=True)
    assert '<span class="dept-title-short">Deck</span>' in html
    assert '<span class="dept-title-short">Engine</span>' in html


def test_demo_test_titles_are_one_line_on_every_screen_via_css_and_shared_js():
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[2] / 'app' / 'static'
    css = (root / 'css' / 'demo.css').read_text(encoding='utf-8')
    assert '@media (min-width:900px)' in css and 'text-overflow:ellipsis' in css
    assert 'text-overflow:ellipsis' in css.split('@media (min-width:900px)')[0]      # the ellipsis is NOT limited to wide screens
    demo_js = (root / 'js' / 'demo.js').read_text(encoding='utf-8')
    assert 'font-size:14px' not in demo_js.split('function renderTestCard')[1].split('function ')[0]
    shared = (root / 'js' / 'library-tonnage.js').read_text(encoding='utf-8')
    assert 'function libEsc' in shared and 'function toggleLibTitle' in shared
    assert 'function libEsc' not in (root / 'js' / 'library.js').read_text(encoding='utf-8')


def test_phone_layouts_history_all_mistakes_and_library_flag():
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[2] / 'app'
    hist = (root / 'templates' / 'user' / 'history.html').read_text(encoding='utf-8')
    assert hist.count('data-label=') >= 4 and 'history-action-text' in hist
    rm = (root / 'static' / 'css' / 'results-mobile.css').read_text(encoding='utf-8')
    assert 'tr.history-row' in rm and 'min-height: 44px' in rm and 'min-width: 36px' in rm
    am = (root / 'static' / 'css' / 'all-mistakes.css').read_text(encoding='utf-8')
    assert 'minmax(min(380px, 100%), 1fr)' in am and 'overflow-wrap: anywhere' in am
    lib = (root / 'templates' / 'user' / 'library.html').read_text(encoding='utf-8')
    assert "tonnage_flow('showDept', 'fi', true)" in lib and 'dept-country.css' in lib


def test_landing_loads_the_demo_limit_popup_script(client):
    html = client.get('/').get_data(as_text=True)
    assert 'js/demo-limit-popup.js' in html


def test_phone_mock_sits_in_the_left_half_on_phones_and_tablets():
    import pathlib
    css = (pathlib.Path(__file__).resolve().parents[2] / 'app' / 'static' / 'css' / 'landing-radar.css').read_text(encoding='utf-8')
    block = css.split('@media (max-width: 899px) {')[1].split('}')[0:3]
    assert any('right: 50%' in b for b in block)


def test_faq_ends_with_the_all_mistakes_question(client):
    html = client.get('/').get_data(as_text=True)
    faq = html.split('Често задавани въпроси')[1].split('</section>')[0]
    assert faq.rindex('Какво е режимът „Всички грешки“?') > faq.rindex('Как работи режимът „Грешки“?')
    assert faq.count('class="faq-item"') == 7 and 'без ограничение колко пъти ги зареждаш' in faq


def test_faq_explains_test_and_mix(client):
    html = client.get('/').get_data(as_text=True)
    faq = html.split('Често задавани въпроси')[1].split('</section>')[0]
    assert 'Как работят режимите Тест и Микс?' in faq
    assert faq.index('Какво е симулаторът?') < faq.index('Как работят режимите Тест и Микс?') < faq.index('Мога ли да пробвам, преди да платя?')


def test_footer_news_and_blog_open_the_small_notice_popup(client):
    html = client.get('/').get_data(as_text=True)
    assert 'id="landingNoticeModal"' in html and 'js/landing-notice.js' in html
    assert '[["newsClick"],["!prevent"]]' in html and '[["blogClick"],["!prevent"]]' in html
    assert 'Under Construction</p>' not in html


def test_phone_runs_down_to_the_slogan_on_phones_and_shows_two_tests(html):
    css = (ROOT / 'app/static/css/landing-radar.css').read_text(encoding='utf-8')
    mobile = css.split('@media (max-width: 899px) {')[1].split('\n}\n')[0]
    assert '--ph: calc(var(--sh) * 0.97 - var(--hdr) - 112px)' in mobile and 'font-size: calc(var(--pw) / 21.4)' in mobile
    block = html.split('id="radar"')[1].split('id="plans"')[0]
    assert block.count('class="lp-test"') == 2 and block.count('class="lp-res"') == 3


def test_radar_has_fewer_blips():
    js = (ROOT / 'app/static/js/radar-bg.js').read_text(encoding='utf-8')
    assert 'const SHIPS = 12;' in js


def test_desktop_phone_is_smaller_and_hugs_the_left_edge():
    css = (ROOT / 'app/static/css/landing-radar.css').read_text(encoding='utf-8')
    base = [l for l in css.splitlines() if l.startswith('.lp-phone {')][0]
    assert 'calc(35vw * 2.0556)' in base and 'left: 0;' in base and 'right: 54%' not in base
    assert 'left: auto; right: 50%' in css   # phones keep the right-anchored layout


def test_desktop_radar_runs_under_a_slightly_transparent_phone():
    css = (ROOT / 'app/static/css/landing-radar.css').read_text(encoding='utf-8')
    assert 'clip-path: inset(0 0 0 46%)' not in css
    assert '@media (min-width: 900px) { .lp-phone { background: rgba(11,19,43,0.84); } }' in css


def test_landing_has_no_news_section_and_no_header_news_link(client):
    html = client.get('/').get_data(as_text=True)
    assert 'id="news"' not in html and 'newsGrid' not in html and 'landing-news.js' not in html
    assert 'href="#news"' not in html and 'newsHeaderClick' not in html
    nav = html.split('id="navstrip"')[1].split('</nav>')[0] + html.split('id="mobileMenu"')[1].split('mobile-menu-btns')[0]
    assert 'News' not in nav and 'Contact' in nav
    assert '[["newsClick"],["!prevent"]]' in html                   # the footer News stays
    css = open('app/static/css/landing.css', encoding='utf-8').read()
    assert '.news-' not in css and '#news' not in css


def test_new_signups_are_open_by_default():
    src = open('app/services/registration_gate.py', encoding='utf-8').read()
    assert 'REGISTRATIONS_PAUSED = False' in src


def test_contact_is_a_standard_popup_without_the_support_center_note(client):
    html = client.get('/').get_data(as_text=True)
    box = html.split('id="contactModal"')[1].split('<!-- Legal Modals')[0]
    assert 'class="auth-overlay"' in html.split('id="contactModal"')[1][:80] or 'auth-overlay' in html.split('id="contactModal"')[1][:80]
    assert 'auth-panel narrow center' in box and 'dn-icon' in box
    assert 'info@maradtest.com' in box and 'support@maradtest.com' in box and 'До 24 часа' in box
    assert 'Support Center' not in box and 'mailto:' not in box and box.count('data-email="support@maradtest.com"') == 1
    assert html.count('"openContactModal"') == 3 and '"openLegalModal","contact"' not in html
    assert client.get('/contact').status_code == 404


def test_how_it_works_subtitle_says_four_steps(client):
    html = client.get('/').get_data(as_text=True)
    assert 'Четири стъпки до успешния изпит' in html and 'Three steps' not in html


def test_radar_rings_and_sweep_flow_on_into_the_section_below(html):
    flow = html.split('class="radar-flow"')[1].split('id="bridge"')[0]
    assert flow.index('data-radar') < flow.index('id="radar"') < flow.index('class="modes-sec"')      # one canvas over both sections
    css = (ROOT / 'app/static/css/landing-radar.css').read_text(encoding='utf-8')
    assert 'z-index: 1; pointer-events: none' in css
    js = (ROOT / 'app/static/js/radar-bg.js').read_text(encoding='utf-8')
    assert 'ctx.rect(0, 0, W, Hp); ctx.clip()' in js and js.count('ctx.rect(0, 0, W, Hp)') == 1 and "'destination-out'" in js      # the ships/boxes are clipped to the radar section; the disc and the rings fade out below it


def test_dark_radar_background_melts_into_the_photo_below():
    css = (ROOT / 'app/static/css/landing-modes.css').read_text(encoding='utf-8')
    rule = css.split('.modes-shade::after')[1].split('}')[0]
    assert 'linear-gradient(to bottom, #040a14' in rule and 'rgba(4,10,20,0) 100%' in rule and 'top: 0' in rule


def test_bridge_photo_fades_into_the_plans_background():
    css = open('app/static/css/landing-bridge.css', encoding='utf-8').read()
    assert '.bridge-sec::after' in css and '#0a2540' in css
    assert '--navy2:#0a2540' in open('app/static/css/landing.css', encoding='utf-8').read()


def test_radar_rings_continue_up_and_fade_into_how_it_works():
    css = (ROOT / 'app/static/css/landing-radar.css').read_text(encoding='utf-8')
    js = (ROOT / 'app/static/js/radar-bg.js').read_text(encoding='utf-8')
    assert '--up: 100px' in css
    assert "getPropertyValue('--up')" in js and 'ctx.translate(0, O)' in js and "'destination-over'" in js


def test_how_it_works_and_faq_have_soft_section_transitions():
    css = (ROOT / 'app/static/css/landing.css').read_text(encoding='utf-8')
    assert '.how-sec::after' in css and '.faq-sec::before' in css
    assert '.cmp-sec::after' not in css      # the plans section itself is not covered; the dark flows down into the FAQ instead


def test_landing_is_bulgarian_and_carries_the_search_keywords(client):
    html = client.get('/').get_data(as_text=True)
    assert '<html lang="bg">' in html
    title = html.split('<title>')[1].split('</title>')[0]
    assert title.strip() == 'Тестове за изпити пред Морска администрация'
    h1 = html.split('<h1>')[1].split('</h1>')[0]
    assert 'Тестове за изпити пред Морска администрация' in h1 and 'за палуба и машина' in h1
    assert 'правоспособност на море' in html.split('class="faq-intro"')[1].split('</p>')[0]
    hero = html.split('class="hero-sub"')[1].split('</p>')[0]
    assert hero.lstrip('>').startswith('Тестове за степени с въпроси от Морска администрация:') and 'тестове МА' not in hero and 'Самоподготовка' not in hero
    en_hero = client.get('/en').get_data(as_text=True).split('class="hero-sub"')[1].split('</p>')[0]
    assert en_hero.lstrip('>').startswith('Tests by grade with questions from the Bulgarian Maritime Administration:') and 'Self-study' not in en_hero
    assert 'name="description"' in html and 'Тестове за степен и тестови въпроси за правоспособност на море' in html.split('name="description"')[1][:300]


def test_english_landing_is_kept_at_en_with_a_language_switch(client):
    bg = client.get('/').get_data(as_text=True)
    en = client.get('/en').get_data(as_text=True)
    assert '<html lang="en">' in en and '<html lang="bg">' in bg
    assert 'Bulgarian Maritime Administration Exam Tests' in en and 'Tests for Bulgarian Maritime Administration exams' in en and 'Как работи' not in en
    assert 'Тестове за изпити пред Морска администрация' not in en.split('<body')[1] and 'faq-intro' in en and 'В Марад тест решаваш' not in en
    assert 'href="/en"' in bg and 'href="/"' in en.split('<body')[1]
    for page in (bg, en):
        assert 'hreflang="bg"' in page and 'hreflang="en"' in page and 'hreflang="x-default"' in page
    assert 'rel="canonical" href="' in en and '/en"' in en.split('rel="canonical"')[1][:80]
    assert '/en</loc>' in client.get('/sitemap.xml').get_data(as_text=True)


def test_language_menu_is_a_flag_dropdown_and_the_choice_is_remembered(client):
    bg = client.get('/').get_data(as_text=True)
    head = bg.split('<header')[1].split('</header>')[0]
    assert 'id="langBtn"' in head and 'id="langMenu"' in head and 'lang-caret' not in head
    assert head.count('class="lang-flag"') == 3                      # current flag + two in the list
    en_head = client.get('/en').get_data(as_text=True).split('<header')[1].split('</header>')[0]
    assert 'id="langBtn"' in en_head and en_head.count('class="lang-flag"') == 3   # the picker is on both languages
    menu = head.split('id="langMenu"')[1]
    assert 'href="/"' in menu and 'href="/en"' in menu and 'Български' in menu and 'English' in menu
    assert 'js/lang-switch.js' in bg and 'css/lang-switch.css' in bg
    assert ' onclick=' not in head and '<script' not in head and '<style' not in head
    # choosing English is remembered: "/" then opens the English landing
    client.set_cookie('landing_lang', 'en')
    r = client.get('/')
    assert r.status_code == 302 and r.headers['Location'].endswith('/en')
    client.set_cookie('landing_lang', 'bg')
    assert client.get('/').status_code == 200 and client.get('/en').status_code == 200
    client.delete_cookie('landing_lang')


def test_reviews_title_says_users_not_customers(client):
    html = client.get('/').get_data(as_text=True)
    assert 'Какво казват нашите потребители' in html and 'нашите клиенти' not in html


def test_landing_images_have_keyword_alts_and_light_webp_for_phones(client):
    import os
    html = client.get('/').get_data(as_text=True)
    for alt in ('Тестове Морска администрация', 'Тестове за степен', 'Морски тестове', 'Тестове за степен МА', 'Подготовка за правоспособност на море', 'Механици ремонтират главната машина'):
        assert 'alt="%s' % alt in html, alt
    assert '<h2 class="radar-slogan">Тестове МА' in html
    # phones/tablets get WebP, laptops keep the original; the lighthouse is one URL (no second ?v= copy)
    assert 'media="(max-width: 600px)"' in html and 'media="(max-width: 1024px)"' in html
    assert 'lighthouse-clean-m.webp' in html and 'lighthouse-clean-t.webp' in html and 'bridge-watch-m.webp' in html
    assert html.count("img/lighthouse-clean.jpg") == 2
    assert 'url_for' not in html
    img = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'static', 'img')
    for f in ('lighthouse-clean-m.webp', 'lighthouse-clean-t.webp', 'bridge-watch-m.webp', 'how-it-works-bg-m.webp'):
        assert os.path.getsize(os.path.join(img, f)) < 80 * 1024, f
    assert 'how-it-works-bg-m.webp' in open(os.path.join(img, '..', 'css', 'landing.css')).read()
    en = client.get('/en').get_data(as_text=True)
    assert 'A test in the light reading theme' in en and 'Тестове Морска администрация' not in en


def test_bulgarian_landing_has_exactly_one_h1(client):
    bg = client.get('/').get_data(as_text=True)
    assert bg.count('<h1') == 1 and '<h2 class="cmp-h1">Избери плана' in bg


def test_language_picker_has_initials_on_all_screens(client):
    for path, cur, other in (('/', 'BG', 'EN'), ('/en', 'EN', 'BG')):
        head = client.get(path).get_data(as_text=True).split('<header')[1].split('</header>')[0]
        assert head.count('class="lang-code"') == 3 and '>%s</span>' % cur in head and '>%s</span>' % other in head
    css = open('app/static/css/lang-switch.css').read()
    assert '.lang-flag{display:none}' in css and '@media (max-width:900px){\n  .lang-flag' not in css


def test_language_picker_has_no_frames_or_focus_rings():
    css = open('app/static/css/lang-switch.css').read()
    assert '.lang-btn:focus,.lang-btn:focus-visible' in css and 'outline:none' in css and 'outline:2px' not in css


def test_bridge_slogans_carry_keywords_in_bulgarian_and_stay_short(client):
    """Видимите слогани на снимките в каросела: ключови думи в подзаглавието, слоганите са кратки; английската версия е непроменена."""
    html = client.get('/').get_data(as_text=True)
    slogans = re.findall(r'<p class="bridge-slogan">(.*?)</p>', html)
    subs = re.findall(r'<p class="bridge-sub">(.*?)</p>', html)
    assert len(slogans) == len(subs) == 6
    assert all(len(h) <= 50 for h in slogans)
    joined = ' '.join(subs) + ' ' + ' '.join(slogans)
    for kw in ('Морска администрация', 'Тестови въпроси за степен', 'правоспособност на море', 'Тестове по степени', 'палубна команда', 'машинна команда', 'изпълнително, оперативно и командно ниво'):
        assert kw in joined, kw
    en = client.get('/en').get_data(as_text=True)
    assert 'Prepare for the Bulgarian Maritime exam' in en and 'Подготви се за изпита' not in en


def test_english_landing_is_optimised_for_bulgarian_maritime_administration_exam_searches(client):
    """/en: заглавие, описание, H1, абзац, слогани и alt с „Bulgarian Maritime Administration“ (без самотно MARAD, което е американската администрация)."""
    en = client.get('/en').get_data(as_text=True)
    title = en.split('<title>')[1].split('</title>')[0].strip()
    assert title == 'Bulgarian Maritime Administration Exam Tests' and len(title) <= 60
    desc = re.search(r'name="description" content="(.*?)"', en).group(1)
    assert 'Bulgarian Maritime Administration exams' in desc and 20 < len(desc) <= 155
    h1 = en.split('<h1>')[1].split('</h1>')[0]
    assert 'Bulgarian Maritime Administration' in h1 and 'deck and engine' in h1
    assert 'Bulgarian Maritime Administration exam questions' in en.split('class="faq-intro"')[1].split('</p>')[0]
    slogans = re.findall(r'<p class="bridge-slogan">(.*?)</p>', en)
    subs = re.findall(r'<p class="bridge-sub">(.*?)</p>', en)
    assert len(slogans) == len(subs) == 6 and all(len(x) <= 50 for x in slogans)
    assert sum('Bulgarian Maritime Administration' in x for x in subs) >= 4
    assert any('ratings' in x and 'management level officers' in x for x in subs) and not any('support' in x for x in subs)
    alts = re.findall(r'<img[^>]*class="bridge-img"[^>]*alt="(.*?)"', en) or re.findall(r'<img[^>]*alt="(.*?)"[^>]*class="bridge-img"', en)
    import html as _html
    alts = [_html.unescape(a) for a in alts]
    assert len(alts) >= 6 and all(len(a) <= 125 for a in alts), [len(a) for a in alts]
    assert any('exam' in a.lower() for a in alts)


def test_language_is_also_the_last_row_of_the_phone_menu_and_hidden_in_the_header_on_phones(client):
    for url, cur in (('/', 'bg'), ('/en', 'en')):
        html = client.get(url).get_data(as_text=True)
        menu = html.split('id="mobileMenu"')[1].split('</header>')[0].split('<section class="hero">')[0]
        row = menu.split('class="mobile-menu-lang"')[1]
        assert 'data-lang="bg"' in row and 'data-lang="en"' in row
        assert menu.index('mobile-menu-btns') < menu.index('mobile-menu-lang')            # under the buttons, i.e. the last row
        assert f'class="on" data-on-click' in row and ' onclick=' not in row
    css = (ROOT / 'app/static/css/landing.css').read_text()
    assert '.topbar .lang-pick{display:none}' in css
