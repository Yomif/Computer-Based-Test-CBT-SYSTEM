"""
User Model
Handles student and instructor accounts using OOP principles.
"""

from models.database import db
from datetime import datetime
import bcrypt


class User(db.Model):
    """
    Represents a system user (student or instructor).
    Uses bcrypt for password security.
    """
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='student')  # 'student' or 'instructor'
    class_name = db.Column(db.String(60), nullable=True)   # e.g. "Grade 10A"
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationship to exam attempts
    attempts = db.relationship('ExamAttempt', backref='student', lazy=True)

    def set_password(self, password: str) -> None:
        """Hash and store password securely using bcrypt."""
        salt = bcrypt.gensalt()
        self.password_hash = bcrypt.hashpw(
            password.encode('utf-8'), salt
        ).decode('utf-8')

    def check_password(self, password: str) -> bool:
        """Verify a password against the stored hash."""
        return bcrypt.checkpw(
            password.encode('utf-8'),
            self.password_hash.encode('utf-8')
        )

    def is_instructor(self) -> bool:
        """Check if this user has instructor privileges."""
        return self.role == 'instructor'

    def get_latest_attempt(self):
        """Return the most recent exam attempt for this user."""
        return ExamAttempt.query.filter_by(user_id=self.id)\
            .order_by(ExamAttempt.started_at.desc()).first()

    def __repr__(self):
        return f'<User {self.email} [{self.role}]>'


class ExamAttempt(db.Model):
    """
    Records a student's exam session including answers and timing.
    """
    __tablename__ = 'exam_attempts'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    exam_id = db.Column(db.Integer, db.ForeignKey('exams.id'), nullable=True)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    submitted_at = db.Column(db.DateTime, nullable=True)
    score = db.Column(db.Integer, nullable=True)
    total_questions = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default='in_progress')  # in_progress, submitted

    def mark_submitted(self, score: int, total: int) -> None:
        """Record submission time and score."""
        self.submitted_at = datetime.utcnow()
        self.score = score
        self.total_questions = total
        self.status = 'submitted'

    def duration_seconds(self) -> int:
        """Calculate how long the student took in seconds."""
        if self.submitted_at:
            return int((self.submitted_at - self.started_at).total_seconds())
        return 0

    def __repr__(self):
        return f'<ExamAttempt user={self.user_id} status={self.status}>'
