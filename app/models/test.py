from ..extensions import db
from datetime import datetime
import json

class Test(db.Model):
    """Тестове (качени от admin)"""
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(20), nullable=False)   # deck / engine
    level = db.Column(db.String(50), default='Operational Level')
    questions_json = db.Column(db.Text, nullable=False)   # JSON с въпросите
    question_count = db.Column(db.Integer, default=0)
    # Броячи, записани при качването (admin списъкът ги сравнява с текущите). NULL = тестът е качен преди тази функция -> 'N/A'.
    questions_at_upload = db.Column(db.Integer, nullable=True)
    images_at_upload = db.Column(db.Integer, nullable=True)
    # Тонаж на плавателния съд: 'over_500' / 'up_to_500' (services/tonnage.py). NULL = още не е зададен.
    tonnage = db.Column(db.String(20), nullable=True)
    administration = db.Column(db.String(10), nullable=True)   # BG ... (services/administration.py): по чии правила е тестът
    # US: JSON list of the USCG exams (ONC03, GLI05 ...) the module belongs to (services/us_deck.py); NULL = not assigned (shown under every position)
    exam_codes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_demo = db.Column(db.Boolean, default=False)
    results = db.relationship('TestResult', backref='test', lazy=True)

    def get_questions(self):
        return json.loads(self.questions_json)

    def get_playable_questions(self):
        """Въпросите, които се дават на потребителите: без тези, чийто верен отговор админът още не е отбелязал."""
        from app.services.administration import shows_category_tags
        from app.services.question_review import playable
        from app.services.question_tag import with_tags
        questions = playable(self.get_questions())
        return with_tags(questions) if shows_category_tags(self.administration) else questions


class DemoVisit(db.Model):
    """Всяко показване на демо попъпа за абонамент (след лимита от отговори в публичното демо)"""
    id = db.Column(db.Integer, primary_key=True)
    ip_hash = db.Column(db.String(64), nullable=False)  # SHA256 на IP - GDPR safe
    visited_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_agent = db.Column(db.String(200), default='')  # браузър


class TestImage(db.Model):
    """Снимки към въпроси — пазят се trайно в базата (не на диска на
    контейнера, който е ephemeral и се изтрива при всеки redeploy)."""
    id = db.Column(db.Integer, primary_key=True)
    test_id = db.Column(db.Integer, db.ForeignKey('test.id'), nullable=False)
    question_id = db.Column(db.Integer, nullable=False)  # q['id']
    image_data = db.Column(db.Text, nullable=True)  # base64, NULL ако е в R2
    format = db.Column(db.String(10), default='jpg')  # jpg / png
    storage = db.Column(db.String(10), default='db')  # 'db' или 'r2'
    r2_key = db.Column(db.String(255))  # пътят в R2 bucket-а, ако storage='r2'

