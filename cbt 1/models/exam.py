"""
Exam Model
Stores exam metadata, questions, and options using OOP principles.
"""

from models.database import db
from datetime import datetime
import json


class Exam(db.Model):
    """
    Represents an exam created by an instructor.
    Contains questions stored as JSON.
    """
    __tablename__ = 'exams'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    time_limit_minutes = db.Column(db.Integer, default=30)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    questions_json = db.Column(db.Text, default='[]')  # JSON list of questions

    # Relationship to attempts
    attempts = db.relationship('ExamAttempt', backref='exam', lazy=True)

    def set_questions(self, questions: list) -> None:
        """Serialize and store questions as JSON."""
        self.questions_json = json.dumps(questions)

    def get_questions(self) -> list:
        """Deserialize and return questions list."""
        return json.loads(self.questions_json or '[]')

    def question_count(self) -> int:
        """Return total number of questions."""
        return len(self.get_questions())

    def time_limit_seconds(self) -> int:
        """Return time limit in seconds for JavaScript timer."""
        return self.time_limit_minutes * 60

    def __repr__(self):
        return f'<Exam "{self.title}" [{self.question_count()} questions]>'


class Question:
    """
    Value object representing a single exam question.
    Not a DB model — stored as JSON inside Exam.
    """
    def __init__(self, text: str, options: list, correct_index: int, question_number: int = 1):
        self.text = text
        self.options = options          # List of answer strings
        self.correct_index = correct_index  # Index of correct option
        self.question_number = question_number

    def to_dict(self) -> dict:
        """Serialize to dictionary for JSON storage."""
        return {
            'number': self.question_number,
            'text': self.text,
            'options': self.options,
            'correct_index': self.correct_index
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'Question':
        """Deserialize from dictionary."""
        return cls(
            text=data['text'],
            options=data['options'],
            correct_index=data['correct_index'],
            question_number=data.get('number', 1)
        )
