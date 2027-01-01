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
