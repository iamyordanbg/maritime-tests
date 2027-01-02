"""Настройки за четене на тестовете по подразбиране — единствен източник (слайдерите са на 5).
Тема по подразбиране: Light (бялата, 'white'). Нов потребител (и 'Reset to Default') я получава; промените на логнат потребител се пазят в акаунта,
докато той сам не ги смени. Копие в браузъра: DEFAULT_PREFS в app/static/js/reading-prefs.js (тест следи да съвпадат)."""
DEFAULT_THEME = 'white'

# Themes a user can choose in Reading settings (the dark and ink themes were removed from the panel; their CSS stays for other pages).
SELECTABLE_THEMES = ('light', 'white')


def selectable_theme(theme):
    """The saved theme if it can still be chosen, otherwise the default one (users who had chosen dark / ink / the old sepia)."""
    return theme if theme in SELECTABLE_THEMES else DEFAULT_THEME


# Solving pages only (Test / Mix / Mistakes / All Mistakes; not the simulator):
# how the questions are shown - 'list' = one long strip, 'single' = one question at a time like the simulator,
# and whether the correct answer is shown right after the choice (False = hidden until the end, as it always was).
TEST_LAYOUTS = ('list', 'single')
DEFAULT_TEST_LAYOUT = 'list'
DEFAULT_REVEAL_ANSWERS = False
# All Mistakes -> Load and Test: the questions by number ('order') or shuffled ('mix'), each with its own choice
QUESTION_ORDERS = ('order', 'mix')
DEFAULT_MISTAKES_ORDER = 'order'
DEFAULT_TEST_ORDER = 'order'


def default_preferences():
    """What 'Reset to Default' gives, in the form of GET /api/test-preferences (the Windows program resets without internet)."""
    return {'q_font_size': 5, 'a_font_size': 5, 'highlight_intensity': 5, 'theme': DEFAULT_THEME, 'bg_brightness': 5, 'font_weight': 5,
            'image_size': 5, 'q_font_family': 'default', 'a_font_family': 'default', 'q_bold': True, 'a_bold': False,
            'test_layout': DEFAULT_TEST_LAYOUT, 'reveal_answers': DEFAULT_REVEAL_ANSWERS,
            'mistakes_order': DEFAULT_MISTAKES_ORDER, 'test_order': DEFAULT_TEST_ORDER}


def preferences_of(user):
    """The saved settings of the user: GET /api/test-preferences and the pages of the tests (window.READING_PREFS)."""
    return {
        'q_font_size': user.pref_q_font_size if user.pref_q_font_size is not None else 5,
        'a_font_size': user.pref_a_font_size if user.pref_a_font_size is not None else 5,
        'highlight_intensity': user.pref_highlight_intensity if user.pref_highlight_intensity is not None else 5,
        'theme': selectable_theme(user.pref_theme),
        'bg_brightness': user.pref_bg_brightness if user.pref_bg_brightness is not None else 5,
        'font_weight': user.pref_font_weight if user.pref_font_weight is not None else 5,
        'image_size': user.pref_image_size if user.pref_image_size is not None else 5,
        'q_font_family': user.pref_q_font_family or 'default',
        'a_font_family': user.pref_a_font_family or 'default',
        'q_bold': user.pref_q_bold if user.pref_q_bold is not None else True,
        'a_bold': user.pref_a_bold if user.pref_a_bold is not None else False,
        'test_layout': user.pref_test_layout if user.pref_test_layout in TEST_LAYOUTS else DEFAULT_TEST_LAYOUT,
        'reveal_answers': user.pref_reveal_answers if user.pref_reveal_answers is not None else DEFAULT_REVEAL_ANSWERS,
        'mistakes_order': user.pref_mistakes_order or DEFAULT_MISTAKES_ORDER,
        'test_order': user.pref_test_order or DEFAULT_TEST_ORDER,
    }
