"""
Single Email Model
Handles individual email sending and tracking
"""

from datetime import datetime, timezone
from app.database import db

class StandaloneEmail(db.Model):
    """Model for standalone individual email records"""
    __tablename__ = 'standalone_emails'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Email content
    recipient_email = db.Column(db.String(120), nullable=False)
    recipient_name = db.Column(db.String(100))
    subject = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text, nullable=False)
    
    # Sender information
    from_name = db.Column(db.String(100), nullable=False)
    from_email = db.Column(db.String(120), nullable=False)
    reply_to = db.Column(db.String(120))
    
    # SMTP configuration
    smtp_account_id = db.Column(db.Integer, db.ForeignKey('smtp_accounts.id'), nullable=False)
    
    # Status tracking
    status = db.Column(db.Enum('draft', 'sending', 'sent', 'failed', name='email_status'), default='draft')
    sent_at = db.Column(db.DateTime(timezone=True))
    error_message = db.Column(db.Text)
    
    # Email tracking (for future analytics)
    opened_at = db.Column(db.DateTime(timezone=True))
    clicked_at = db.Column(db.DateTime(timezone=True))
    tracking_id = db.Column(db.String(255), unique=True)
    
    # Metadata
    priority = db.Column(db.Enum('low', 'normal', 'high', name='email_priority'), default='normal')
    scheduled_at = db.Column(db.DateTime(timezone=True))
    
    # Timestamps
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    user = db.relationship('User', backref='single_emails')
    smtp_account = db.relationship('SMTPAccount', backref='single_emails')
    
    def __repr__(self):
        return f'<SingleEmail {self.id}: {self.subject} to {self.recipient_email}>'
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'recipient_email': self.recipient_email,
            'recipient_name': self.recipient_name,
            'subject': self.subject,
            'body': self.body,
            'from_name': self.from_name,
            'from_email': self.from_email,
            'reply_to': self.reply_to,
            'smtp_account_id': self.smtp_account_id,
            'status': self.status,
            'sent_at': self.sent_at.isoformat() if self.sent_at else None,
            'error_message': self.error_message,
            'opened_at': self.opened_at.isoformat() if self.opened_at else None,
            'clicked_at': self.clicked_at.isoformat() if self.clicked_at else None,
            'tracking_id': self.tracking_id,
            'priority': self.priority,
            'scheduled_at': self.scheduled_at.isoformat() if self.scheduled_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            # Include SMTP account info
            'smtp_account': {
                'id': self.smtp_account.id,
                'email': self.smtp_account.email,
                'provider': self.smtp_account.provider,
                'smtp_server': self.smtp_account.smtp_server,
                'smtp_port': self.smtp_account.smtp_port
            } if self.smtp_account else None
        }
    
    def to_summary_dict(self):
        """Convert to summary dictionary for list views"""
        return {
            'id': self.id,
            'recipient_email': self.recipient_email,
            'recipient_name': self.recipient_name,
            'subject': self.subject,
            'from_name': self.from_name,
            'from_email': self.from_email,
            'status': self.status,
            'sent_at': self.sent_at.isoformat() if self.sent_at else None,
            'priority': self.priority,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'smtp_provider': self.smtp_account.provider if self.smtp_account else None,
            'has_opened': bool(self.opened_at),
            'has_clicked': bool(self.clicked_at)
        }
    
    def mark_as_sent(self):
        """Mark email as successfully sent"""
        self.status = 'sent'
        self.sent_at = datetime.now(timezone.utc)
        self.error_message = None
    
    def mark_as_failed(self, error_message):
        """Mark email as failed with error message"""
        self.status = 'failed'
        self.error_message = error_message
        self.sent_at = None
    
    def mark_as_sending(self):
        """Mark email as currently being sent"""
        self.status = 'sending'
        self.error_message = None
    
    def mark_as_opened(self):
        """Mark email as opened (for tracking)"""
        if not self.opened_at:
            self.opened_at = datetime.now(timezone.utc)
    
    def mark_as_clicked(self):
        """Mark email as clicked (for tracking)"""
        if not self.clicked_at:
            self.clicked_at = datetime.now(timezone.utc)
        # Also mark as opened if not already
        self.mark_as_opened()
    
    @classmethod
    def get_user_emails(cls, user_id, page=1, per_page=20, status=None, search=None):
        """Get paginated emails for a user with optional filtering"""
        query = cls.query.filter_by(user_id=user_id)
        
        # Filter by status
        if status:
            query = query.filter_by(status=status)
        
        # Search in subject, recipient email, or recipient name
        if search:
            search_term = f'%{search}%'
            query = query.filter(
                db.or_(
                    cls.subject.ilike(search_term),
                    cls.recipient_email.ilike(search_term),
                    cls.recipient_name.ilike(search_term)
                )
            )
        
        # Order by creation date (newest first)
        query = query.order_by(cls.created_at.desc())
        
        return query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
    
    @classmethod
    def get_stats(cls, user_id):
        """Get email statistics for a user"""
        total = cls.query.filter_by(user_id=user_id).count()
        sent = cls.query.filter_by(user_id=user_id, status='sent').count()
        failed = cls.query.filter_by(user_id=user_id, status='failed').count()
        draft = cls.query.filter_by(user_id=user_id, status='draft').count()
        opened = cls.query.filter(cls.user_id == user_id, cls.opened_at.isnot(None)).count()
        clicked = cls.query.filter(cls.user_id == user_id, cls.clicked_at.isnot(None)).count()
        
        return {
            'total': total,
            'sent': sent,
            'failed': failed,
            'draft': draft,
            'opened': opened,
            'clicked': clicked,
            'open_rate': (opened / sent * 100) if sent > 0 else 0,
            'click_rate': (clicked / sent * 100) if sent > 0 else 0
        }
