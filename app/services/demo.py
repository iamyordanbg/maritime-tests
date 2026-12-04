"""Публично демо (без регистрация): въпроси БЕЗ верните отговори и лимит на отговорите.

Демото не праща нищо към сървъра и не записва нищо (резултат, статистика, акаунт): оценка и преглед са функции на платения абонамент.
Верните отговори не стигат до браузъра изобщо — не е достатъчно да са скрити на екрана, защото се четат от кода на страницата.
Затова въпросите се пресяват по СПИСЪК НА РАЗРЕШЕНИТЕ полета (ново поле във въпроса не излиза в демото, докато не бъде разрешено тук).
"""
DEMO_ANSWER_LIMIT = 10          # единствен източник: толкова отговора дава демото, после предлага абонамент

DEMO_MODES = ('test', 'mix', 'simulator')     # какво се отваря от Try free demo (грешките се трупат с акаунта — не са налични)

_QUESTION_KEYS = ('id', 'question', 'image', 'has_image')
_OPTION_KEYS = ('letter', 'text', 'image', 'has_image')


def public_questions(questions):
    """Копие на въпросите само с полетата, нужни за показване — без isCorrect и без друго, което издава верния отговор."""
    return [{**{k: q[k] for k in _QUESTION_KEYS if k in q},
             'options': [{k: o[k] for k in _OPTION_KEYS if k in o} for o in q.get('options') or ()]}
            for q in questions]


# Level / department keys of a test, as the free demo groups it into position cards (one source for the demo page and the SEO pages).
LEVEL_KEYS = {
    'Operational Level': 'operational', 'operational level': 'operational',
    'operational': 'operational', 'Оперативно ниво': 'operational',
    'Management Level': 'management', 'management level': 'management',
    'management': 'management', 'Мениджърско ниво': 'management',
    'ETO': 'eto', 'eto': 'eto',
    'Master Level': 'master', 'master level': 'master',
    'master': 'master', 'Капитанско ниво': 'master',
    'Support Level': 'support', 'support level': 'support',
    'support': 'support',
    'Rating Level': 'support',   # demo ratings section
}


def level_key(level):
    return LEVEL_KEYS.get(level) or LEVEL_KEYS.get((level or '').strip()) or 'operational'


def category_key(category):
    """'deck' or 'engine'."""
    cat = (category or '').lower().strip()
    return cat if cat in ('deck', 'engine') else ('deck' if 'deck' in cat or 'палуб' in cat else 'engine')
