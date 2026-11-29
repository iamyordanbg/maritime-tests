"""Нива при качване на тест: едно нива, или комбинирано (създава по един тест за всяко ниво)."""

BOTH_OPERATIONAL_MANAGEMENT = 'Operational + Management Level'

# Комбинирана опция -> реалните нива, за които се създава отделен тест
COMBINED_LEVELS = {
    BOTH_OPERATIONAL_MANAGEMENT: ['Operational Level', 'Management Level'],
}


def expand_levels(level):
    """Връща списък с реалните нива за избраната в менюто стойност."""
    return list(COMBINED_LEVELS.get(level, [level]))
