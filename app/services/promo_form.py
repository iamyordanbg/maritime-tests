"""Проверка на числовите полета от формата за ново промо (CLAUDE.md правило 4 — логиката е в services, не в route).

Нищо не се налучква: празна или невалидна стойност е грешка, не се подменя със стойност по подразбиране.
"""

REQUIRED_NUMBERS = (
    ('duration_days', 'Duration after activation'),
    ('activation_window_days', 'Active period'),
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


def parse_price(raw):
    """(цена, None) или (None, грешка). Цената е задължителна; 0 е позволена (безплатно промо), отрицателна — не."""
    try:
        price = float(str(raw if raw is not None else '').strip().replace(',', '.'))
    except ValueError:
        return None, 'Price: enter a number (0 or more)'
    if price < 0 or price != price:
        return None, 'Price: enter a number (0 or more)'
    return price, None


def parse_choice(raw, allowed, label):
    """(стойност, None) или (None, грешка) — само от разрешените; нищо не се подменя мълчаливо."""
    value = (raw or '').strip()
    if value not in allowed:
        return None, f'{label}: choose one of {", ".join(allowed)}'
    return value, None


def parse_promo_numbers(form, usage_limit_type):
    """(числа, None) или (None, грешка). usage_limit_count е задължително само при custom лимит."""
    numbers = {}
    no_expiry = form.get('no_expiry') in ('1', 'true', 'on')   # the code stays valid until the admin deletes it
    for field, label in REQUIRED_NUMBERS:
        if field == 'activation_window_days' and no_expiry:
            numbers[field] = None
            continue
        numbers[field], error = _positive_int(form.get(field), label)
        if error:
            return None, error
    numbers['usage_limit_count'] = None
    if usage_limit_type == 'custom':
        numbers['usage_limit_count'], error = _positive_int(form.get('usage_limit_count'), USAGE_LIMIT_LABEL)
        if error:
            return None, error
    return numbers, None
