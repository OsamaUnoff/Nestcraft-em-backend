"""
Recipient Models
Handles recipient lists and individual recipients
"""

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.sql import func
from datetime import datetime
import json

# Import the shared db instance
from app.database import db

class RecipientList(db.Model):
    """Email recipient lists"""
    __tablename__ = 'recipient_lists'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    recipient_count = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=func.now())
    updated_at = db.Column(db.DateTime, default=func.now(), onupdate=func.now())
    total_recipients = db.Column(db.Integer, default=0)
    active_recipients = db.Column(db.Integer, default=0)
    csv_filename = db.Column(db.String(255))
    csv_upload_date = db.Column(db.DateTime)
    csv_rows_processed = db.Column(db.Integer, default=0)
    csv_rows_failed = db.Column(db.Integer, default=0)

    # Relationships
    recipients = db.relationship('Recipient', backref='recipient_list', lazy='dynamic', cascade='all, delete-orphan')

    def __repr__(self):
        return f'<RecipientList {self.name}>'

    def update_counts(self):
        """Update recipient counts"""
        self.total_recipients = self.recipients.count()
        self.active_recipients = self.recipients.filter_by(is_active=True).count()
        self.recipient_count = self.total_recipients

    def to_dict(self):
        """Convert to dictionary"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'name': self.name,
            'description': self.description,
            'recipient_count': self.recipient_count,
            'is_active': self.is_active,
            'total_recipients': self.total_recipients,
            'active_recipients': self.active_recipients,
            'csv_filename': self.csv_filename,
            'csv_upload_date': self.csv_upload_date.isoformat() if self.csv_upload_date else None,
            'csv_rows_processed': self.csv_rows_processed,
            'csv_rows_failed': self.csv_rows_failed,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class Recipient(db.Model):
    """Individual email recipients"""
    __tablename__ = 'recipients'

    id = db.Column(db.Integer, primary_key=True)
    list_id = db.Column(db.Integer, db.ForeignKey('recipient_lists.id'), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    first_name = db.Column(db.String(50))
    last_name = db.Column(db.String(50))
    phone = db.Column(db.String(20))
    company = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, default=True)
    is_subscribed = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=func.now())
    updated_at = db.Column(db.DateTime, default=func.now(), onupdate=func.now())
    custom_fields = db.Column(db.Text)  # JSON string for custom fields

    def __repr__(self):
        return f'<Recipient {self.email}>'

    @property
    def full_name(self):
        """Get full name"""
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        elif self.first_name:
            return self.first_name
        elif self.last_name:
            return self.last_name
        return ""

    def get_custom_fields(self):
        """Get custom fields as dictionary"""
        if self.custom_fields:
            try:
                return json.loads(self.custom_fields)
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}

    def set_custom_fields(self, fields_dict):
        """Set custom fields from dictionary"""
        if fields_dict:
            self.custom_fields = json.dumps(fields_dict)
        else:
            self.custom_fields = None

    def get_custom_field(self, field_name, default=None):
        """Get specific custom field"""
        custom_fields = self.get_custom_fields()
        return custom_fields.get(field_name, default)

    def to_dict(self):
        """Convert to dictionary"""
        return {
            'id': self.id,
            'list_id': self.list_id,
            'email': self.email,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'phone': self.phone,
            'company': self.company,
            'full_name': self.full_name,
            'is_active': self.is_active,
            'is_subscribed': self.is_subscribed,
            'custom_fields': self.get_custom_fields(),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        } 