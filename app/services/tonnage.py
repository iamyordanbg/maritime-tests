"""Тонаж на плавателния съд за тест: единствен източник на допустимите стойности и етикетите им."""

TONNAGES = {
    'over_500': '500 GT or more',
    'up_to_500': 'Up to 500 GT',
}


def is_valid(value):
    return value in TONNAGES


# Комбинирана опция при качване/редакция: един тест за всеки тонаж (както „Operational + Management Level“ за нива)
BOTH = 'both'
TONNAGE_CHOICES = {**TONNAGES, BOTH: '500 GT or more + Up to 500 GT'}


def is_valid_choice(value):
    """Валидна стойност от менюто: реален тонаж или комбинираната опция."""
    return value in TONNAGE_CHOICES


def expand_tonnages(value):
    """Реалните тонажи за избраната в менюто стойност (комбинираната -> и двата)."""
    return list(TONNAGES) if value == BOTH else [value]
