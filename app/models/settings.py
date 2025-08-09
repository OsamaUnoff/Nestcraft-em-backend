"""
Settings Models
Handles application settings and limits
"""

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

# Import the shared db instance
from app.database import db

class Settings(db.Model):
    """Application settings"""
    __tablename__ = 'settings'

    id = db.Column(db.Integer, primary_key=True)
    daily_email_limit = db.Column(db.Integer, default=1000)
    hourly_email_limit = db.Column(db.Integer, default=100)
    max_contacts = db.Column(db.Integer, default=10000)
    max_smtp_accounts = db.Column(db.Integer, default=5)
    spam_check_enabled = db.Column(db.Boolean, default=True)
    spam_threshold = db.Column(db.Float, default=5.0)
    default_sender_name = db.Column(db.String(100), default="NestCraft Mailer")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f'<Settings {self.id}>'

    def to_dict(self):
        """Convert to dictionary"""
        return {
            'id': self.id,
            'daily_email_limit': self.daily_email_limit,
            'hourly_email_limit': self.hourly_email_limit,
            'max_contacts': self.max_contacts,
            'max_smtp_accounts': self.max_smtp_accounts,
            'spam_check_enabled': self.spam_check_enabled,
            'spam_threshold': self.spam_threshold,
            'default_sender_name': self.default_sender_name,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class EmailLimits(db.Model):
    """Email sending limits tracking"""
    __tablename__ = 'email_limits'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    hour = db.Column(db.Integer, nullable=False)
    emails_sent = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = db.relationship('User', backref='email_limits')

    def __repr__(self):
        return f'<EmailLimits {self.user_id}:{self.date}:{self.hour}>'

class SpamCheckResult(db.Model):
    """Spam check results"""
    __tablename__ = 'spam_check_results'

    id = db.Column(db.Integer, primary_key=True)
    email_id = db.Column(db.Integer, db.ForeignKey('single_emails.id'), nullable=False)
    spam_score = db.Column(db.Float, default=0.0)
    is_spam = db.Column(db.Boolean, default=False)
    details = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    email = db.relationship('SingleEmail', backref='spam_check_results')

    def __repr__(self):
        return f'<SpamCheckResult {self.email_id}:{self.spam_score}>' 