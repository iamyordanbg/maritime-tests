"""
app/models/plan_grant.py
=========================
Всяка покупка на Basic/Plus план е свой собствен запис. Старите покупки (by_department=False):
собствен избран тест, собствен лимит, собствен срок. Купуването на втори
план (дори същия тип) НЕ презаписва/слива предишния — появява се нова карта.
"""

from datetime import datetime
from ..extensions import db


class PlanGrant(db.Model):
    __tablename__ = 'plan_grant'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)

    plan = db.Column(db.String(20), nullable=False)     # basic / plus

    quota = db.Column(db.Integer)          # без default - иначе NULL (без лимит) се записва като него
    tests_used = db.Column(db.Integer, default=0)

    # Планове от 31.12.2026: отварят един департамент; test_ids = избраните тестове, най-новият пръв (services/department_access.py).
    # quota е тогава за всеки тест, NULL = без лимит. False = стара покупка: един тест (library_test_id).
    by_department = db.Column(db.Boolean, default=False, nullable=False)
    department = db.Column(db.String(10), nullable=True)          # deck / engine; None = още няма избран тест
    test_ids = db.Column(db.Text, nullable=True)

    # Собствен избран тест за тази конкретна покупка (както Free/старият модел,
    # но вече за ВСЕКИ grant поотделно, не един общ за целия акаунт)
    library_test_id = db.Column(db.Integer, nullable=True)
    library_selected_at = db.Column(db.DateTime, nullable=True)

    activated_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)

    payment_id = db.Column(db.Integer, db.ForeignKey('payment.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def is_active(self, now=None):
        now = now or datetime.utcnow()
        return self.expires_at and self.expires_at > now
