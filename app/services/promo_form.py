"""Проверка на числовите полета от формата за ново промо (CLAUDE.md правило 4 — логиката е в services, не в route).

Нищо не се налучква: празна или невалидна стойност е грешка, не се подменя със стойност по подразбиране.
"""

REQUIRED_NUMBERS = (
    ('duration_days', 'Duration after activation'),
    ('activation_window_days', 'Activation period'),
    ('topics_allowed', 'Topics allowed'),
    ('tests_quota_override', 'Tests quota'),
)
USAGE_LIMIT_LABEL = 'Usage limit'


def _positive_int(raw, label):
    """(стойност, None) или (None, текст на грешката)."""
    try:
        value = int(str(raw if raw is not None else '').strip())
    except ValueError:
        value = 0
    if value < 1:
        return None, f'{label}: enter a whole number of at least 1'
    return value, None


def parse_promo_numbers(form, usage_limit_type):
    """(числа, None) или (None, грешка). usage_limit_count е задължително само при custom лимит."""
    numbers = {}
    for field, label in REQUIRED_NUMBERS:
        numbers[field], error = _positive_int(form.get(field), label)
        if error:
            return None, error
    numbers['usage_limit_count'] = None
    if usage_limit_type == 'custom':
        numbers['usage_limit_count'], error = _positive_int(form.get('usage_limit_count'), USAGE_LIMIT_LABEL)
        if error:
            return None, error
    return numbers, None
