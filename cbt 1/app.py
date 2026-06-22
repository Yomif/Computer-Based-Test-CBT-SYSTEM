"""
CDT (Computer-Based Test) Web Application
Entry point - initializes and runs the Flask app
"""

from flask import Flask
from models.database import db
from controllers.auth_controller import auth_bp
from controllers.exam_controller import exam_bp
from controllers.instructor_controller import instructor_bp
import os


def create_app():
    """Application Factory Pattern - creates and configures the Flask app."""
    app = Flask(__name__)

    # Configuration
    app.config['SECRET_KEY'] = os.urandom(24)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///cdt_exam.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB upload limit

    # Initialize extensions
    db.init_app(app)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(exam_bp)
    app.register_blueprint(instructor_bp)

    # Create database tables
    with app.app_context():
        db.create_all()
        from models.user import User
        from models.exam import Exam
        # Create default instructor account if not exists
        if not User.query.filter_by(role='instructor').first():
            instructor = User(
                full_name='Instructor',
                email='instructor@school.com',
                role='instructor'
            )
            instructor.set_password('instructor123')
            db.session.add(instructor)
            db.session.commit()
            print("Default instructor created: instructor@school.com / instructor123")

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True)
