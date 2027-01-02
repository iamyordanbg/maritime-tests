"""
tests/integration/test_popup_texts_translated.py
================================================
Попъпите (новина, News Center, резултат от тест, настройки, реклама, вход/регистрация, „Choose Mode“) са изцяло на избрания
език: нито една от тези английски фрази не стои в JS като суров текст (минава през t('...')), и всяка има български запис.
Браузърният тест (български и английски) е пуснат ръчно с Playwright.
"""
from pathlib import Path

from app.services.i18n_bg import BG
from app.services.i18n_bg_js import BG_JS

JS = Path(__file__).resolve().parents[2] / 'app' / 'static' / 'js'
RAW = {   # суров английски текст, който не бива да се връща
    'dash_news_reader.js': ['>Reply</button>', '<h3>Comments</h3>', '>No comments yet. Be the first.<', '>View more comments<', '<h3>More news</h3>', 'placeholder="Write a reply..."'],
    'news_center.js': ['<span>Replying to', "nsToast('Log in", "textContent = 'Post'", '</i> Like\n', '</i> Comment\n', '</i> Share\n'],
    'simulator.js': ['<p>Answered:', '✓ Correct:', '✗ Wrong:', '>Skipped</span>', "'Error submitting the test: '"],
    'test.js': ['<p>Answered:', '✓ Correct:', '✗ Wrong:', "'Submission error: '"],
    'sidebar.js': ['>Sent from:', '>Issued by:', 'Days remaining: $', "label = 'USED'", "label = 'AVAILABLE'", 'Free</strong> plan'],
    'privacy.js': ["'Could not save.", "confirm('Sign", "'Show'", "'Hide'", '>Loading…<'],
    'base.js': ["'Wrong email or password.'", "'Enter all 6 digits.'", "'Something went wrong. Try again.'"],
    'upgrade-ad.js': ["'Pick the plan that fits you'", "'Compare plans →'", "'Learn more →'", "'Most popular'"],
    'library.js': ['<p class="lib-dmt">Test</p>', '>Choose Mode<', "\\'Daily Limit Reached\\'"],
    'dashboard.js': ['title="Click to copy"'],
}


def test_popup_texts_are_not_written_as_raw_english():
    left = []
    for fn, fragments in RAW.items():
        src = (JS / fn).read_text(encoding='utf-8')
        for frag in fragments:
            i = src.find(frag)
            while i != -1:
                if not (frag.startswith("'") and src[max(0, i - 2):i] == 't('):     # t('текст') е преведеният
                    left.append((fn, frag))
                    break
                i = src.find(frag, i + 1)
    assert not left, left


def test_every_popup_text_has_a_bulgarian_entry():
    js_keys = ['Comments', 'No comments yet. Be the first.', 'View more comments', 'More news', 'Write a reply...', 'Post',
               'Answered:', 'Correct:', 'Wrong:', 'Skipped:', 'Skipped', 'Time:', 'minutes', 'Click to copy', 'Wrong email or password.',
               'Enter all 6 digits.', 'Something went wrong. Try again.', 'Choose Mode', 'Daily Limit Reached', 'Pick the plan that fits you',
               'Compare plans →', 'Learn more →', 'Test, Mix and Simulator', 'No limit on solving', 'All tests of one department', 'All tests without internet', '10 accounts for 10 people', '9 months for every account', 'Sign out of all devices, including this one?']
    tpl_keys = ['Price', 'Access', 'Validity', 'Immediately', '12 months', '{n} days', 'Temporary maintenance', 'Log in', 'to comment.']
    assert not [k for k in js_keys if k not in BG_JS], 'JS'
    assert not [k for k in tpl_keys if k not in BG], 'templates'
