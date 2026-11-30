"""Нива при качване на тест: едно нива, или комбинирано (създава по един тест за всяко ниво)."""

BOTH_OPERATIONAL_MANAGEMENT = 'Operational + Management Level'

# Нива, които библиотеката познава (Library: секции по ниво). Друго ниво = грешка при качване/редакция.
VALID_LEVELS = ('Operational Level', 'Management Level', 'Rating Level', 'ETO')

# Комбинирана опция -> реалните нива, за които се създава отделен тест
COMBINED_LEVELS = {
    BOTH_OPERATIONAL_MANAGEMENT: ['Operational Level', 'Management Level'],
}


def expand_levels(level):
    """Връща списък с реалните нива за избраната в менюто стойност."""
    return list(COMBINED_LEVELS.get(level, [level]))


def apply_level_choice(test, level):
    """Прилага избраното в редактора ниво към съществуващ тест.

    Единично ниво -> само сменя нивото на теста. Комбинирана опция -> този тест остава на
    първото ниво, а за всяко останало се създава копие (въпроси + снимки), освен ако вече има
    тест със същото заглавие и ниво. Връща списък със създадените нива.
    """
    from app.extensions import db
    from app.models.test import Test
    from app.utils.images import copy_test_images

    levels = expand_levels(level)
    test.level = levels[0]
    db.session.commit()
    created = []
    for lv in levels[1:]:
        if Test.query.filter_by(title=test.title, level=lv, category=test.category).first():
            continue
        copy = Test(title=test.title, category=test.category, level=lv,
                    questions_json=test.questions_json, question_count=test.question_count,
                    questions_at_upload=test.questions_at_upload, images_at_upload=test.images_at_upload, tonnage=test.tonnage,
                    is_demo=False)
        db.session.add(copy)
        db.session.commit()
        copy_test_images(test.id, copy.id)
        created.append(lv)
    return created


def invalid_levels(level):
    """Нивата от избраната стойност (комбинираната се разгъва), които библиотеката не познава."""
    return [lv for lv in expand_levels(level) if lv not in VALID_LEVELS]
