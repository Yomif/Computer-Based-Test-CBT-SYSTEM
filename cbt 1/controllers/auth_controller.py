"""
Auth Controller
Handles user registration, login, and logout using Flask Blueprints.
"""

from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from models.database import db
from models.user import User

auth_bp = Blueprint('auth', __name__)


class AuthManager:
    """
    Manager class that handles all authentication logic.
    Separates business logic from route handlers.
    """

    @staticmethod
    def register_user(full_name: str, email: str, password: str,
                      confirm: str, class_name: str) -> tuple:
        """
        Validate and register a new student account.
        Returns (success: bool, message: str)
        """
        if not all([full_name, email, password, confirm, class_name]):
            return False, 'All fields are required, including your class.'
        if password != confirm:
            return False, 'Passwords do not match.'
        if len(password) < 6:
            return False, 'Password must be at least 6 characters.'
        if User.query.filter_by(email=email.lower()).first():
            return False, 'An account with this email already exists.'

        user = User(
            full_name=full_name.strip(),
            email=email.lower().strip(),
            class_name=class_name.strip(),
            role='student'
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return True, 'Account created successfully. Please log in.'

    @staticmethod
    def login_user(email: str, password: str) -> tuple:
        """
        Validate credentials and log user in.
        Returns (user: User | None, message: str)
        """
        if not email or not password:
            return None, 'Email and password are required.'
        user = User.query.filter_by(email=email.lower().strip()).first()
        if not user or not user.check_password(password):
            return None, 'Invalid email or password.'
        return user, 'Login successful.'


auth_manager = AuthManager()


# ─── Routes ────────────────────────────────────────────────

@auth_bp.route('/')
def index():
    """Redirect root to login page."""
    return redirect(url_for('auth.login'))


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Login page for all users."""
    if 'user_id' in session:
        return redirect(url_for('exam.dashboard'))

    error = None
    if request.method == 'POST':
        email = request.form.get('email', '')
        password = request.form.get('password', '')
        user, msg = auth_manager.login_user(email, password)
        if user:
            session['user_id'] = user.id
            session['user_name'] = user.full_name
            session['user_role'] = user.role
            session['user_email'] = user.email
            if user.is_instructor():
                return redirect(url_for('instructor.dashboard'))
            return redirect(url_for('exam.dashboard'))
        else:
            error = msg

    return render_template('login.html', error=error)


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Student registration page."""
    if 'user_id' in session:
        return redirect(url_for('exam.dashboard'))

    error = None
    success = None
    if request.method == 'POST':
        full_name = request.form.get('full_name', '')
        email = request.form.get('email', '')
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        class_name = request.form.get('class_name', '')
        ok, msg = auth_manager.register_user(full_name, email, password, confirm, class_name)
        if ok:
            success = msg
        else:
            error = msg

    return render_template('register.html', error=error, success=success)


@auth_bp.route('/logout')
def logout():
    """Clear session and redirect to login."""
    session.clear()
    return redirect(url_for('auth.login'))
