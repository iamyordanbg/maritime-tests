"""Тонаж на плавателния съд за тест: единствен източник на допустимите стойности и етикетите им."""

TONNAGES = {
    'over_500': '500 GT or more',
    'up_to_500': 'Up to 500 GT',
}


def is_valid(value):
    return value in TONNAGES
