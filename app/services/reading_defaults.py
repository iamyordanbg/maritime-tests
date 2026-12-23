"""Настройки за четене на тестовете по подразбиране — единствен източник (слайдерите са на 5).
Тема по подразбиране: Light (бялата, 'white'). Нов потребител (и 'Reset to Default') я получава; промените на логнат потребител се пазят в акаунта,
докато той сам не ги смени. Копие в браузъра: DEFAULT_PREFS в app/static/js/reading-prefs.js (тест следи да съвпадат)."""
DEFAULT_THEME = 'white'

# Themes a user can choose in Reading settings (the dark and ink themes were removed from the panel; their CSS stays for other pages).
SELECTABLE_THEMES = ('light', 'white')


def selectable_theme(theme):
    """The saved theme if it can still be chosen, otherwise the default one (users who had chosen dark / ink / the old sepia)."""
    return theme if theme in SELECTABLE_THEMES else DEFAULT_THEME
