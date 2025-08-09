"""
Campaign Models
Handles email campaign and tracking
"""

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import json

# Import the shared db instance
from app.database import db

class BulkCampaign(db.Model):
    """Bulk email campaigns"""
    __tablename__ = 'campaigns'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text, nullable=False)

    # Sender fields (matching actual DB schema)
    from_name = db.Column(db.String(100), nullable=False)
    from_email = db.Column(db.String(120), nullable=False)
    reply_to = db.Column(db.String(120))

    smtp_account_id = db.Column(db.Integer, nullable=False)
    recipient_list_id = db.Column(db.Integer, db.ForeignKey('recipient_lists.id'), nullable=True)
    status = db.Column(db.Enum('draft', 'scheduled', 'sending', 'sent', 'paused', 'cancelled', 'failed', name='campaign_status'))
    scheduled_at = db.Column(db.DateTime)
    sent_at = db.Column(db.DateTime)

    # Progress tracking (matching actual DB schema)
    recipient_count = db.Column(db.Integer, default=0)
    sent_count = db.Column(db.Integer, default=0)
    failed_count = db.Column(db.Integer, default=0)
    open_count = db.Column(db.Integer, default=0)
    click_count = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = db.relationship('User', backref='campaigns')

    def __repr__(self):
        return f'<BulkCampaign {self.name}>'

    def to_dict(self):
        """Convert to dictionary"""
        from datetime import datetime

        def safe_isoformat(value):
            """Safely convert datetime to isoformat string"""
            if value is None:
                return None
            if isinstance(value, str):
                return value  # Already a string
            if hasattr(value, 'isoformat'):
                return value.isoformat()
            return str(value)

        def parse_json_field(field):
            """Safely parse JSON field"""
            if not field:
                return None
            try:
                return json.loads(field)
            except (json.JSONDecodeError, TypeError):
                return None

        return {
            'id': self.id,
            'name': self.name,
            'subject': self.subject,
            'content': self.content,
            'body': self.content,  # Alias for compatibility
            'from_name': self.from_name,
            'from_email': self.from_email,
            'reply_to': self.reply_to,
            'smtp_account_id': self.smtp_account_id,
            'recipient_list_id': self.recipient_list_id,
            'status': self.status,
            'scheduled_at': safe_isoformat(self.scheduled_at),
            'sent_at': safe_isoformat(self.sent_at),
            'recipient_count': self.recipient_count,
            'sent_count': self.sent_count,
            'failed_count': self.failed_count,
            'open_count': self.open_count,
            'click_count': self.click_count,
            'created_at': safe_isoformat(self.created_at),
            'updated_at': safe_isoformat(self.updated_at)
        }

    def get_analytics_summary(self):
        """Get campaign analytics summary"""
        sent = self.sent_count or 0
        opened = self.open_count or 0
        clicked = self.click_count or 0
        failed = self.failed_count or 0

        return {
            'total_recipients': self.recipient_count or 0,
            'emails_sent': sent,
            'emails_failed': failed,
            'emails_opened': opened,
            'emails_clicked': clicked,
            'delivery_rate': (sent / (sent + failed) * 100) if (sent + failed) > 0 else 0,
            'open_rate': (opened / sent * 100) if sent > 0 else 0,
            'click_rate': (clicked / sent * 100) if sent > 0 else 0,
        }

class SingleEmail(db.Model):
    """Single email tracking"""
    __tablename__ = 'single_emails'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    campaign_id = db.Column(db.Integer, db.ForeignKey('campaigns.id'))
    recipient_id = db.Column(db.Integer, db.ForeignKey('recipients.id'))
    to_email = db.Column(db.String(150), nullable=False)
    subject = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, sent, failed, bounced
    sent_at = db.Column(db.DateTime)
    error_message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relationships (removed backref to avoid table existence issues)
    user = db.relationship('User')
    # campaign = db.relationship('BulkCampaign')  # Commented out to avoid backref issues
    # recipient = db.relationship('Recipient')    # Commented out to avoid backref issues

    def __repr__(self):
        return f'<SingleEmail {self.to_email}:{self.status}>'

class CampaignRecipient(db.Model):
    """Campaign recipient tracking"""
    __tablename__ = 'campaign_recipients'

    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey('campaigns.id'), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey('recipients.id'), nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, sent, failed, bounced
    sent_at = db.Column(db.DateTime)
    error_message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relationships (commented out to avoid table existence issues)
    # campaign = db.relationship('BulkCampaign', backref='campaign_recipients')
    # recipient = db.relationship('Recipient', backref='campaign_recipients')

    def __repr__(self):
        return f'<CampaignRecipient {self.campaign_id}:{self.recipient_id}>'

class CampaignLog(db.Model):
    """Campaign activity logging"""
    __tablename__ = 'campaign_logs'

    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey('campaigns.id'), nullable=False)
    level = db.Column(db.String(20), default='info')  # info, warning, error
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relationships (commented out to avoid table existence issues)
    # campaign = db.relationship('BulkCampaign', backref='logs')

    def __repr__(self):
        return f'<CampaignLog {self.campaign_id}:{self.level}>' 