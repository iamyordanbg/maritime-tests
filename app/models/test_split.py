"""
app/models/test_split.py
========================
Тест, разделен на части от Начало: на колко части и кой пореден кръг се решава. Решените части са в TestResult (вид part_2_4, part_round).
Правилата са в app/services/test_split.py.
"""
from ..extensions import db


class TestSplit(db.Model):
    __tablename__ = 'test_split'
    __table_args__ = (db.UniqueConstraint('user_id', 'test_id', name='uq_test_split'),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    test_id = db.Column(db.Integer, nullable=False, index=True)
    parts = db.Column(db.Integer, nullable=False)
    round = db.Column(db.Integer, nullable=False, default=1)          # нов кръг: всички части са решени или е избрано друго деление
    active = db.Column(db.Boolean, nullable=False, default=True)          # False = тестът е върнат цял; решените части се помнят
