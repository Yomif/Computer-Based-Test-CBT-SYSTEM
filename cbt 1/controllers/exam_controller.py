"""
Exam Controller
Handles the student exam flow: dashboard → start → take → submit → results.
"""

from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify
from models.database import db
from models.exam import Exam
from models.user import User, ExamAttempt
from datetime import datetime
import json

exam_bp = Blueprint('exam', __name__)


def login_required(f):
    """Decorator to protect student routes."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


class ExamManager:
    """
    Manager class handling exam session logic and scoring.
    """

    @staticmethod
    def get_active_exam() -> Exam:
        """Return the most recently created active exam."""
        return Exam.query.filter_by(is_active=True)\
            .order_by(Exam.created_at.desc()).first()

    @staticmethod
    def start_attempt(user_id: int, exam_id: int) -> ExamAttempt:
        """Create a new exam attempt record."""
        attempt = ExamAttempt(user_id=user_id, exam_id=exam_id)
        db.session.add(attempt)
        db.session.commit()
        return attempt

    @staticmethod
    def score_answers(questions: list, answers: dict) -> tuple:
        """
        Score submitted answers against correct answers.
        Returns (score: int, total: int, results: list)
        """
        score = 0
        results = []
        for q in questions:
            qnum = str(q['number'])
            submitted = answers.get(qnum)
            correct = str(q['correct_index'])
            is_correct = submitted == correct
            if is_correct:
                score += 1
            results.append({
                'number': q['number'],
                'text': q['text'],
                'options': q['options'],
                'submitted': int(submitted) if submitted is not None else None,
                'correct': q['correct_index'],
                'is_correct': is_correct
            })
        return score, len(questions), results


exam_manager = ExamManager()


# ─── Routes ────────────────────────────────────────────────

@exam_bp.route('/dashboard')
@login_required
def dashboard():
    """Student landing page after login."""
    if session.get('user_role') == 'instructor':
        return redirect(url_for('instructor.dashboard'))
    exam = exam_manager.get_active_exam()
    user = User.query.get(session['user_id'])
    return render_template('student_dashboard.html', exam=exam, user=user)


@exam_bp.route('/start_exam/<int:exam_id>')
@login_required
def start_exam(exam_id):
    """Begin the exam — creates an attempt and launches the timed exam page."""
    exam = Exam.query.get_or_404(exam_id)
    attempt = exam_manager.start_attempt(session['user_id'], exam_id)
    session['attempt_id'] = attempt.id
    session['exam_start_time'] = datetime.utcnow().isoformat()
    return render_template(
        'exam.html',
        exam=exam,
        questions=exam.get_questions(),
        time_limit_seconds=exam.time_limit_seconds()
    )


@exam_bp.route('/submit_exam', methods=['POST'])
@login_required
def submit_exam():
    """Process exam submission and calculate score."""
    attempt_id = session.get('attempt_id')
    attempt = ExamAttempt.query.get(attempt_id) if attempt_id else None

    if not attempt or attempt.status == 'submitted':
        return redirect(url_for('exam.dashboard'))

    exam = Exam.query.get(attempt.exam_id)
    answers = {k.replace('q', ''): v for k, v in request.form.items() if k.startswith('q')}
    score, total, results = exam_manager.score_answers(exam.get_questions(), answers)
    attempt.mark_submitted(score, total)
    db.session.commit()

    # Store results in session for display
    session['last_score'] = score
    session['last_total'] = total
    session['last_results'] = json.dumps(results)

    return redirect(url_for('exam.results'))


@exam_bp.route('/results')
@login_required
def results():
    """Show congratulations and score after submission."""
    score = session.get('last_score', 0)
    total = session.get('last_total', 0)
    results = json.loads(session.get('last_results', '[]'))
    percentage = round((score / total * 100)) if total > 0 else 0
    return render_template('results.html',
                           score=score,
                           total=total,
                           percentage=percentage,
                           results=results,
                           user_name=session.get('user_name'))
