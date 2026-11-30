"""Брой снимки към всеки тест (за брояча в админ панела): снимки на въпроси + снимки на отговори, записани в TestImage."""
from sqlalchemy import func

from app.extensions import db
from app.models.test import TestImage


def image_counts_by_test():
    """{test_id: брой записани снимки}. Тест без снимки няма запис — истинска нула."""
    return dict(db.session.query(TestImage.test_id, func.count(TestImage.id)).group_by(TestImage.test_id).all())
