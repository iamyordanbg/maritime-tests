"""
app/models/test_progress.py
===========================
Започнат и незавършен тест - по един за всеки вид решаване (тест, микс, грешки, симулатор ...) на всеки тест. Пази се в акаунта, за да
продължи на друго устройство. Правилата са в app/services/test_progress.py.
"""
from datetime import datetime
from ..extensions import db


class TestProgress(db.Model):
    __tablename__ = 'test_progress'
    __table_args__ = (db.UniqueConstraint('user_id', 'test_id', 'type', name='uq_test_progress'),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    test_id = db.Column(db.Integer, nullable=False, index=True)
    type = db.Column(db.String(20), nullable=False)
    question_ids_json = db.Column(db.Text, nullable=False)          # въпросите в реда, в който са показани
    answers_json = db.Column(db.Text, nullable=False)
    at = db.Column(db.Integer, default=0)          # последният отговорен въпрос (пореден номер от 0)
    seconds = db.Column(db.Integer, default=0)          # минало време; за симулатора - оставащо
    shuffled = db.Column(db.Boolean, default=False)
    revealed = db.Column(db.Boolean, default=False)          # вече са показвани верни отговори (TestResult.revealed)
    saved_at = db.Column(db.DateTime, default=datetime.utcnow)
