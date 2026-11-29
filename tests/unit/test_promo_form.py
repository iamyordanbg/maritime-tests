from app.services.promo_form import parse_promo_numbers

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
