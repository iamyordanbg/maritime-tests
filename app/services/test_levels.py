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


def apply_level_choice(test, level, tonnage=None):
    """Прилага избраното в редактора ниво към съществуващ тест.

    Единично ниво -> само сменя нивото на теста. Комбинирана опция -> този тест остава на
    първото ниво, а за всяко останало се създава копие (въпроси + снимки), освен ако вече има
    тест със същото заглавие и ниво. Копието пази демо статуса на теста (демо тест -> демо копия).
    Вече съществуващ тест не се пипа. Връща списък със създадените нива.
    """
    from app.extensions import db
    from app.models.test import Test
    from app.utils.images import copy_test_images

    from app.services.tonnage import expand_tonnages, TONNAGES
    levels = expand_levels(level)
    tonnages = expand_tonnages(tonnage or test.tonnage)
    test.level, test.tonnage = levels[0], tonnages[0]
    db.session.commit()
    created = []
    for lv, tn in [(lv, tn) for lv in levels for tn in tonnages][1:]:
        if Test.query.filter_by(title=test.title, level=lv, tonnage=tn, category=test.category).first():
            continue
        copy = Test(title=test.title, category=test.category, level=lv,
                    questions_json=test.questions_json, question_count=test.question_count,
                    questions_at_upload=test.questions_at_upload, images_at_upload=test.images_at_upload, tonnage=tn, administration=test.administration,
                    exam_codes=test.exam_codes, is_demo=test.is_demo)      # копие на демо тест е демо и то — демото излиза и за двата тонажа/нива
        db.session.add(copy)
        db.session.commit()
        copy_test_images(test.id, copy.id)
        created.append(lv if len(tonnages) == 1 else f'{lv} / {TONNAGES[tn]}')
    return created


def invalid_levels(level):
    """Нивата от избраната стойност (комбинираната се разгъва), които библиотеката не познава."""
    return [lv for lv in expand_levels(level) if lv not in VALID_LEVELS]
