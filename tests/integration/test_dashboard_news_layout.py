"""
tests/integration/test_dashboard_news_layout.py
===============================================
Регресия: на телефон новинарският блок на dashboard трябва да е с ФИКСИРАНО поле за снимката,
което заема цялата свободна височина - така лентата с гледания/коментари/харесвания е винаги на
едно и също място над картите на тестовете, независимо от пропорциите
на снимката (преди това широка снимка оставяше до 300px празно място под лентата).
Пълният браузърен тест (320/360/390/393/412/430px, снимки квадратна/широка/висока/без снимка)
е пуснат ръчно с Playwright.
"""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[2] / 'app' / 'static' / 'css' / 'dashboard-mobile.css').read_text(encoding='utf-8')


def _rule(selector_start):
    m = re.search(r'^\s*' + re.escape(selector_start) + r'\s*\{([^}]*)\}', CSS, re.M)
    assert m, f'rule {selector_start!r} not found'
    return m.group(1)


def test_news_block_is_half_of_the_visible_screen():
    news = _rule('#newsWidget:has(.dash-news-item)')
    assert 'height: 50vh; height: 50dvh' in news and 'flex: 0 0 auto' in news        # 50vh е резерва за стари браузъри
    assert 'min-height: 230px' not in news


def test_picture_is_laid_over_a_fixed_field_and_fills_it_cropped():
    img = _rule('.dash-news-item-img')
    assert 'position: absolute' in img and 'inset: 0' in img
    assert 'grid-area: 2 / 1 / 3 / 2' in img           # изрични краища - иначе полето се разтяга и върху лентата
    assert 'object-fit: cover' in img and 'object-fit: contain' not in img
    assert 'object-position: center top' in img            # снимката започва от горния си ръб
    assert 'max-height' not in img


def test_no_magic_screen_height_reserve_left():
    assert 'nimg-reserve' not in CSS


def test_phone_news_title_is_two_lines_with_the_padding_on_the_head_row():
    """Заглавието е най-много 2 реда с многоточие; padding е на реда с аватара, не на clamp-натия <p> (иначе излиза края на 3-ия ред)."""
    title = _rule('.dash-news-item-title')
    assert '-webkit-line-clamp: 2' in title and 'overflow: hidden' in title and 'padding' not in title
    head = _rule('.dash-news-item-head')
    assert 'grid-area: 1 / 1' in head and 'padding' in head


def test_phone_opened_post_is_full_screen_with_a_square_edge_to_edge_picture():
    """Отворена новина на телефон: снимка от ръб до ръб, без заоблени ъгли и без рамка; търсачката е скрита, докато се чете."""
    feed = (Path(__file__).resolve().parents[2] / 'app' / 'static' / 'css' / 'news-feed.css').read_text(encoding='utf-8')
    phone = feed[feed.index('@media (max-width: 767px)'):]
    assert re.search(r'#newsPostImage \{ order: 3; padding: 0 0 12px; \}', phone)
    assert re.search(r'#newsPostImage img \{[^}]*border-radius: 0 !important', phone)
    assert 'border-radius: 10px !important' not in feed
    assert '.nc-search-wrap { display: none; }' in phone and '#newsDetailView[style*="block"]' in phone


def test_desktop_reader_title_scrolls_with_the_post_and_has_no_footer():
    """Четецът на компютър: заглавието е първото нещо в скролиращото тяло (не в хедър), няма 'All news' и час в долния ръб."""
    js = (Path(__file__).resolve().parents[2] / 'app' / 'static' / 'js' / 'dash_news_reader.js').read_text(encoding='utf-8')
    head = js[js.index('<div class="dash-news-modal-head">'):js.index('<div id="dashNewsBody">')]
    assert 'dashNewsTitle' not in head                                      # not in the fixed header any more
    assert '<article class="dnr-post">\n        <h2 id="dashNewsTitle"></h2>' in js
    assert 'All news' not in js and 'dashNewsMeta' not in js and 'dash-news-modal-foot' not in js


def test_desktop_reader_has_a_title_search_in_its_header():
    """Четецът на компютър има търсачка (по заглавие) в хедъра, както News Center на телефон; хедърът не съдържа заглавието."""
    root = Path(__file__).resolve().parents[2] / 'app' / 'static'
    js = (root / 'js' / 'dash_news_reader.js').read_text(encoding='utf-8')
    head = js[js.index('<div class="dash-news-modal-head">'):js.index('<div id="dashNewsBody">')]
    assert 'id="dnrSearch"' in head and 'dashNewsSearch' in head and 'dashNewsTitle' not in head
    assert 'function dashNewsSearch' in js and 'title.toLowerCase().includes(needle)' in js
    css = (root / 'css' / 'dash-news-reader.css').read_text(encoding='utf-8')
    assert re.search(r'\.dnr-search-input \{[^}]*height: 40px', css)


def test_dashboard_news_title_is_20px_on_every_screen():
    """Заглавието на новината в таблото е 20px (на компютър и на телефон); не се връща към 13/14/15px."""
    desk = (Path(__file__).resolve().parents[2] / 'app' / 'static' / 'css' / 'dashboard.css').read_text(encoding='utf-8')
    desktop = desk[desk.index('@media (min-width: 768px)'):]
    assert re.search(r'\.dash-news-item-title \{[^}]*font-size: 20px', desktop)
    assert len(re.findall(r'\.dash-news-item-title \{[^}]*font-size: 20px', CSS)) == 2          # phone + small phone
    assert not re.search(r'\.dash-news-item-title \{[^}]*font-size: 1[3457]px', CSS)


def test_dashboard_news_modal_image_is_whole_and_uncapped_on_every_screen():
    css = (Path(__file__).resolve().parents[2] / 'app' / 'static' / 'css' / 'dash-news-reader.css').read_text(encoding='utf-8')
    rule = css.split('.dash-news-modal-img {', 1)[1].split('}', 1)[0]
    assert 'height: auto' in rule and 'max-height: none' in rule and 'object-fit: contain' in rule
    assert '58vh' not in css and 'max-height: 200px; object-fit: cover' not in css
    assert 'width: min(92vw, 600px)' in css          # the lane: a square picture fits the visible part of the popup


ROOT = Path(__file__).resolve().parents[2] / 'app'


def test_reader_styles_live_only_in_dash_news_reader_css():
    """Прозорецът за четене на новина има един дом за стила - ползва го и таблото, и админ панелът."""
    for f in ('dashboard.css', 'dashboard-mobile.css'):
        css = (ROOT / 'static' / 'css' / f).read_text(encoding='utf-8')
        assert '.dash-news-modal' not in css and '.dash-news-overlay' not in css and '#dashNewsBody' not in css, f
    reader = (ROOT / 'static' / 'css' / 'dash-news-reader.css').read_text(encoding='utf-8')
    assert '.dash-news-modal {' in reader and '.dash-news-overlay {' in reader and '@media (max-width: 767px)' in reader
    assert 'z-index: 10002' in reader


def test_admin_opens_posts_in_the_same_reader_as_users():
    admin = (ROOT / 'templates' / 'layouts' / 'admin_sidebar.html').read_text(encoding='utf-8')
    assert 'css/dash-news-reader.css' in admin and 'js/dash_news_reader.js' in admin
    assert admin.index('js/news_center.js') < admin.index('js/dash_news_reader.js')
    js = (ROOT / 'static' / 'js' / 'news_center.js').read_text(encoding='utf-8')
    body = js.split('async function openNewsPost(', 1)[1].split('currentNewsPostId = id;', 1)[0]
    assert 'isNewsAdmin()' in body and 'openDashNewsPost(id)' in body and 'min-width: 768px' in body


def test_share_button_copies_the_link_and_shows_a_two_second_notice_under_it():
    js = (ROOT / 'static' / 'js' / 'news_center.js').read_text(encoding='utf-8')
    share = js.split('async function newsSharePost(', 1)[1].split('async function shareNsPost', 1)[0]
    assert 'navigator.share' not in js                       # no system share sheet with app choices
    assert 'nsCopyText(url)' in share and 'nsShowCopied(btn, url)' in share
    assert 'setTimeout(() => tip.remove(), 2000)' in js and 'execCommand' in js        # 2 seconds; copies on plain http too
    css = (ROOT / 'static' / 'css' / 'news-feed.css').read_text(encoding='utf-8')
    assert re.search(r'\.ns-copied \{[^}]*animation: ns-copied 2s', css) and '@keyframes ns-copied' in css
    reader = (ROOT / 'static' / 'js' / 'dash_news_reader.js').read_text(encoding='utf-8')
    assert "document.getElementById('dnrShareBtn'))" in reader


def test_reader_cards_end_a_cut_off_text_with_see_more_and_open_the_whole_post():
    js = (ROOT / 'static' / 'js' / 'dash_news_reader.js').read_text(encoding='utf-8')
    card = js.split('function dnrMoreCardHTML(p) {', 1)[1].split('\n}\n', 1)[0]
    assert 'data-on-click=\'[["openDashNewsPost","$num:id"]]\'' in card.split('\n', 2)[0] + card.split('\n', 2)[1]    # the whole card opens the post
    assert 'class="dnr-card-more" hidden>${t(\'See more\')}' in card
    assert 'p.scrollHeight > p.clientHeight + 1' in js and js.count('dnrMarkTruncated();') >= 2          # post page + search results
    css = (ROOT / 'static' / 'css' / 'dash-news-reader.css').read_text(encoding='utf-8')
    assert re.search(r'\.dnr-card-more \{[^}]*position: absolute; right: 0; bottom: 0', css)


def test_opened_post_picture_opens_full_screen_on_every_device():
    js = (ROOT / 'static' / 'js' / 'news_lightbox.js').read_text(encoding='utf-8')
    assert "closest('.dash-news-modal-img, #newsPostImage img')" in js           # only the picture of an OPENED post, not list cards
    assert "e.key === 'Escape'" in js and "box.addEventListener('click', closeNewsLightbox)" in js and 'aria-modal' in js
    assert 'onclick' not in js
    css = (ROOT / 'static' / 'css' / 'news-feed.css').read_text(encoding='utf-8')
    box = css.split('.nl-overlay {', 1)[1].split('}', 1)[0]
    assert 'position: fixed' in box and 'inset: 0' in box and 'safe-area-inset' in box
    img = css.split('.nl-img {', 1)[1].split('}', 1)[0]
    assert 'max-width: 100%' in img and 'max-height: 100dvh' in img and 'object-fit: contain' in img
    assert re.search(r'\.nl-close \{[^}]*width: 44px; height: 44px', css)               # a thumb-sized close button
    for tpl in ('user_sidebar.html', 'admin_sidebar.html'):
        html = (ROOT / 'templates' / 'layouts' / tpl).read_text(encoding='utf-8')
        assert 'js/news_lightbox.js' in html, tpl


def test_news_center_post_picture_is_full_width_not_a_200px_crop():
    js = (ROOT / 'static' / 'js' / 'news_center.js').read_text(encoding='utf-8')
    assert 'class="nc-post-img"' in js and 'max-height:200px;object-fit:cover' not in js
    css = (ROOT / 'static' / 'css' / 'news-feed.css').read_text(encoding='utf-8')
    rule = css.split('.nc-post-img {', 1)[1].split('}', 1)[0]
    assert 'width: 100%' in rule and 'height: auto' in rule and 'max-height: none' in rule


def test_the_card_of_a_plan_has_no_time_bar():
    """Оставащите дни са само текст; лентата е само във „Всички грешки“ (броят на грешките)."""
    root = Path(__file__).resolve().parents[2] / 'app' / 'templates' / 'user'
    head = (root / '_dash_cardhead.html').read_text(encoding='utf-8')
    assert '<meter' not in head and 'dash-days-left' in head
    assert 'dash-quota-bar am-bar' in (root / '_all_mistakes_card.html').read_text(encoding='utf-8')
