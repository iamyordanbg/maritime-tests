from app.services.promo_form import parse_choice, parse_price, parse_promo_numbers

FULL = {'duration_days': '30', 'activation_window_days': '14', 'topics_allowed': '2', 'tests_quota_override': '50'}


def test_valid_numbers_are_parsed():
    numbers, error = parse_promo_numbers(FULL, 'single')
    assert error is None and numbers['duration_days'] == 30 and numbers['usage_limit_count'] is None


def test_blank_or_invalid_number_is_an_error_not_a_default():
    for bad in ('', '  ', 'abc', '0', '-3', '2.5'):
        numbers, error = parse_promo_numbers({**FULL, 'topics_allowed': bad}, 'single')
        assert numbers is None and 'Topics allowed' in error
    numbers, error = parse_promo_numbers({k: v for k, v in FULL.items() if k != 'duration_days'}, 'single')
    assert numbers is None and 'Duration' in error


def test_usage_limit_count_required_only_for_custom():
    assert parse_promo_numbers(FULL, 'multiple')[1] is None
    numbers, error = parse_promo_numbers(FULL, 'custom')
    assert numbers is None and 'Usage limit' in error
    numbers, error = parse_promo_numbers({**FULL, 'usage_limit_count': '5'}, 'custom')
    assert error is None and numbers['usage_limit_count'] == 5


def test_price_is_required_and_never_defaults_to_zero():
    assert parse_price('89.90') == (89.9, None)
    assert parse_price('0') == (0.0, None)
    for bad in (None, '', ' ', 'abc', '-1', 'nan'):
        value, error = parse_price(bad)
        assert value is None and 'Price' in error


def test_choice_must_be_one_of_allowed_values():
    assert parse_choice('custom', ('single', 'custom'), 'Limit') == ('custom', None)
    for bad in (None, '', 'other'):
        value, error = parse_choice(bad, ('single', 'custom'), 'Limit')
        assert value is None and 'Limit' in error
