"""
Database module - initializes SQLAlchemy instance
Shared across all models to avoid circular imports
"""

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
