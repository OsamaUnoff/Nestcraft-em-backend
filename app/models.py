from . import db
from sqlalchemy.sql import func
from datetime import datetime, timedelta, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import secrets
import json

# ============================================================================
# USER AUTHENTICATION MODELS
# ============================================================================

class User(UserMixin, db.Model):
    """User model for authentication and user management"""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    company = db.Column(db.String(100))
    phone = db.Column(db.String(20))

    # Account status
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)

    # Security
    failed_login_attempts = db.Column(db.Integer, default=0)
    locked_until = db.Column(db.DateTime)
    last_login = db.Column(db.DateTime)
    verification_token = db.Column(db.String(100))
    reset_token = db.Column(db.String(100))
    reset_token_expires = db.Column(db.DateTime)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    # Note: Relationships removed as database tables don't have user_id foreign keys

    def set_password(self, password):
        """Set password hash"""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Check password"""
        return check_password_hash(self.password_hash, password)

    def generate_verification_token(self):
        """Generate email verification token"""
        self.verification_token = secrets.token_urlsafe(32)
        return self.verification_token

    def generate_reset_token(self):
        """Generate password reset token"""
        self.reset_token = secrets.token_urlsafe(32)
        self.reset_token_expires = datetime.utcnow() + timedelta(hours=1)
        return self.reset_token

    def is_locked(self):
        """Check if account is locked"""
        if self.locked_until and self.locked_until > datetime.utcnow():
            return True
        return False

    def lock_account(self, duration_minutes=15):
        """Lock account for specified duration"""
        self.locked_until = datetime.utcnow() + timedelta(minutes=duration_minutes)
        self.failed_login_attempts = 0

    def unlock_account(self):
        """Unlock account"""
        self.locked_until = None
        self.failed_login_attempts = 0

    def get_full_name(self):
        """Get user's full name"""
        return f"{self.first_name} {self.last_name}"

    def get_stats(self):
        """Get user statistics"""
        # Note: Statistics will need to be calculated differently since tables don't have user_id
        return {
            'recipient_lists': 0,  # Will be calculated differently
            'templates': 0,  # Will be calculated differently
            'total_recipients': 0,  # Will be calculated differently
            'emails_sent': 0  # Will be calculated differently
        }

    def to_dict(self):
        """Convert to dictionary"""
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'company': self.company,
            'phone': self.phone,
            'is_active': self.is_active,
            'is_verified': self.is_verified,
            'is_admin': self.is_admin,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None
        }

    def __repr__(self):
        return f'<User {self.username}>'

# ============================================================================
# LEGACY MODELS (Updated with User Relationships)
# ============================================================================

class Connection(db.Model):
	id =  db.Column(db.Integer, primary_key=True)
	outgoing_hostname = db.Column(db.String(150))
	incoming_hostname = db.Column(db.String(150))
	smtp_port = db.Column(db.Integer)
	imap_port = db.Column(db.Integer)
	date_created = db.Column(db.DateTime(timezone=True), default=func.now())

# SMTPAccount model moved to app/models/smtp.py to avoid conflicts





# ============================================================================
# RECIPIENT MODELS
# ============================================================================

class RecipientList(db.Model):
	"""Email recipient lists"""
	__tablename__ = 'recipient_list'

	id = db.Column(db.Integer, primary_key=True)
	user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)  # User who owns this list
	name = db.Column(db.String(200), nullable=False)
	description = db.Column(db.Text)
	total_recipients = db.Column(db.Integer, default=0)
	active_recipients = db.Column(db.Integer, default=0)

	# CSV Upload tracking
	csv_filename = db.Column(db.String(255))
	csv_upload_date = db.Column(db.DateTime(timezone=True))
	csv_rows_processed = db.Column(db.Integer, default=0)
	csv_rows_failed = db.Column(db.Integer, default=0)

	created_at = db.Column(db.DateTime(timezone=True), default=func.now())
	updated_at = db.Column(db.DateTime(timezone=True), default=func.now(), onupdate=func.now())

	# Relationships
	user = db.relationship('User', backref='recipient_lists')
	recipients = db.relationship('Recipient', backref='recipient_list', lazy='dynamic', cascade='all, delete-orphan')

	def __repr__(self):
		return f'<RecipientList {self.name}>'

	def update_counts(self):
		"""Update recipient counts"""
		self.total_recipients = self.recipients.count()
		self.active_recipients = self.recipients.filter_by(is_active=True).count()
		db.session.commit()

class Recipient(db.Model):
	"""Individual email recipients"""
	__tablename__ = 'recipient'

	id = db.Column(db.Integer, primary_key=True)
	list_id = db.Column(db.Integer, db.ForeignKey('recipient_list.id'), nullable=False)
	email = db.Column(db.String(150), nullable=False)
	first_name = db.Column(db.String(100))
	last_name = db.Column(db.String(100))
	company = db.Column(db.String(150))
	phone = db.Column(db.String(20))
	custom_fields = db.Column(db.JSON)  # Store additional custom data as JSON
	is_active = db.Column(db.Boolean, default=True)
	created_at = db.Column(db.DateTime(timezone=True), default=func.now())
	updated_at = db.Column(db.DateTime(timezone=True), default=func.now(), onupdate=func.now())

	# Unique constraint per list
	__table_args__ = (db.UniqueConstraint('list_id', 'email', name='unique_email_per_list'),)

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
		return self.email.split('@')[0]

	@property
	def is_subscribed(self):
		"""Check if recipient is subscribed (active)"""
		return self.is_active

	@property
	def bounce_count(self):
		"""Get bounce count from custom_fields"""
		import json
		try:
			if self.custom_fields:
				data = json.loads(self.custom_fields)
				return data.get('bounce_count', 0)
		except:
			pass
		return 0

	def set_custom_fields(self, fields_dict):
		"""Set custom fields from dictionary"""
		self.custom_fields = fields_dict if fields_dict else None

	def get_custom_fields(self):
		"""Get all custom fields as dictionary"""
		return self.custom_fields if self.custom_fields else {}

	def get_custom_field(self, field_name, default=None):
		"""Get a specific custom field value"""
		if self.custom_fields and isinstance(self.custom_fields, dict):
			return self.custom_fields.get(field_name, default)
		return default





class Settings(db.Model):
	id = db.Column(db.Integer, primary_key=True)
	# Email sending limits
	daily_email_limit = db.Column(db.Integer, default=1000)
	hourly_email_limit = db.Column(db.Integer, default=100)
	max_contacts = db.Column(db.Integer, default=10000)

	# Spam checking settings
	spam_check_enabled = db.Column(db.Boolean, default=True)
	spam_threshold = db.Column(db.Float, default=5.0)

	# General settings
	del_button_behavior = db.Column(db.String(150), default="trash")
	num_msg_per_page = db.Column(db.Integer, default=10)
	max_smtp_accounts = db.Column(db.Integer, default=5)

	# Default sender info
	default_sender_email = db.Column(db.String(150))
	default_sender_name = db.Column(db.String(150), default="NestCraft Mailer")
	default_smtp_account_id = db.Column(db.Integer, db.ForeignKey('smtp_account.id'))
	default_smtp_account = db.relationship('SMTPAccount')

class EmailLimits(db.Model):
	id = db.Column(db.Integer, primary_key=True)
	date = db.Column(db.Date, default=func.current_date())
	hour = db.Column(db.Integer, default=func.extract('hour', func.now()))
	emails_sent = db.Column(db.Integer, default=0)
	created_at = db.Column(db.DateTime(timezone=True), default=func.now())
	updated_at = db.Column(db.DateTime(timezone=True), default=func.now(), onupdate=func.now())

# Bulk Mailer Models
class BulkCampaign(db.Model):
	"""Enhanced Bulk Email Campaign Model for Email Marketing"""
	__tablename__ = 'campaigns'

	id = db.Column(db.Integer, primary_key=True)
	user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

	# Basic Campaign Information (matching actual DB schema)
	name = db.Column(db.String(200), nullable=False)
	subject = db.Column(db.String(255), nullable=False)
	content = db.Column(db.Text, nullable=False)  # This is the actual field name in DB

	# Sender Information (matching actual DB schema)
	from_email = db.Column(db.String(120), nullable=False)  # This is the actual field name
	from_name = db.Column(db.String(100), nullable=False)   # This is the actual field name
	reply_to = db.Column(db.String(120))  # This is the actual field name

	# References (matching actual DB schema)
	smtp_account_id = db.Column(db.Integer, nullable=False)  # Simplified for now

	# Campaign status (matching actual DB schema)
	status = db.Column(db.Enum('draft', 'scheduled', 'sending', 'sent', 'paused', 'cancelled', 'failed', name='campaign_status'))

	# Scheduling (matching actual DB schema)
	scheduled_at = db.Column(db.DateTime)  # This is the actual field name
	sent_at = db.Column(db.DateTime)       # This is the actual field name

	# Progress tracking (matching actual DB schema)
	recipient_count = db.Column(db.Integer, default=0)  # This is the actual field name
	sent_count = db.Column(db.Integer, default=0)       # This is the actual field name
	failed_count = db.Column(db.Integer, default=0)     # This is the actual field name
	open_count = db.Column(db.Integer, default=0)       # This is the actual field name
	click_count = db.Column(db.Integer, default=0)      # This is the actual field name

	# Timestamps (matching actual DB schema)
	created_at = db.Column(db.DateTime)
	updated_at = db.Column(db.DateTime)

	# Relationships
	user = db.relationship('User', backref='campaigns')

	def to_dict(self):
		"""Convert campaign to dictionary for API responses"""
		return {
			'id': self.id,
			'name': self.name,
			'subject': self.subject,
			'content': self.content,  # Using actual DB field name
			'body': self.content,     # Alias for compatibility
			'from_email': self.from_email,
			'from_name': self.from_name,
			'reply_to': self.reply_to,
			'smtp_account_id': self.smtp_account_id,
			'status': self.status,
			'scheduled_at': self.scheduled_at.isoformat() if self.scheduled_at else None,
			'sent_at': self.sent_at.isoformat() if self.sent_at else None,
			'recipient_count': self.recipient_count or 0,
			'sent_count': self.sent_count or 0,
			'failed_count': self.failed_count or 0,
			'open_count': self.open_count or 0,
			'click_count': self.click_count or 0,
			'created_at': self.created_at.isoformat() if self.created_at else None,
			'updated_at': self.updated_at.isoformat() if self.updated_at else None,
			# Computed fields for compatibility
			'total_recipients': self.recipient_count or 0,
			'emails_sent': self.sent_count or 0,
			'emails_failed': self.failed_count or 0,
			'emails_opened': self.open_count or 0,
			'emails_clicked': self.click_count or 0,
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
			'open_rate': round((opened / max(sent, 1)) * 100, 2) if sent > 0 else 0,
			'click_rate': round((clicked / max(sent, 1)) * 100, 2) if sent > 0 else 0,
			'delivery_rate': round(((sent - failed) / max(sent, 1)) * 100, 2) if sent > 0 else 0
		}

	def can_edit(self):
		"""Check if campaign can be edited"""
		return self.status in ['draft', 'scheduled', 'paused']

	def can_delete(self):
		"""Check if campaign can be deleted"""
		return self.status in ['draft', 'scheduled', 'sent', 'failed', 'cancelled']

	def can_send(self):
		"""Check if campaign can be sent"""
		return self.status in ['draft', 'scheduled'] and (self.recipient_count or 0) > 0

	def can_pause(self):
		"""Check if campaign can be paused"""
		return self.status == 'sending'

	def can_resume(self):
		"""Check if campaign can be resumed"""
		return self.status == 'paused'

class SingleEmail(db.Model):
	"""Individual email sending"""
	__tablename__ = 'single_email'

	id = db.Column(db.Integer, primary_key=True)
	user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)  # User who sent this email
	to_email = db.Column(db.String(150), nullable=False)
	to_name = db.Column(db.String(150))
	subject = db.Column(db.String(500), nullable=False)
	body = db.Column(db.Text, nullable=False)

	# SMTP Account reference
	smtp_account_id = db.Column(db.Integer, db.ForeignKey('smtp_account.id'), nullable=False)
	smtp_account = db.relationship('SMTPAccount', backref='single_emails')

	# User reference
	user = db.relationship('User', backref='single_emails')

	# Status: draft, sent, failed
	status = db.Column(db.String(50), default='draft')
	error_message = db.Column(db.Text)

	# Timestamps
	created_at = db.Column(db.DateTime(timezone=True), default=func.now())
	sent_at = db.Column(db.DateTime(timezone=True))

	def to_dict(self):
		"""Convert to dictionary"""
		return {
			'id': self.id,
			'to_email': self.to_email,
			'to_name': self.to_name,
			'subject': self.subject,
			'body': self.body,
			'smtp_account_id': self.smtp_account_id,
			'status': self.status,
			'error_message': self.error_message,
			'created_at': self.created_at.isoformat() if self.created_at else None,
			'sent_at': self.sent_at.isoformat() if self.sent_at else None
		}

	def __repr__(self):
		return f'<SingleEmail to {self.to_email}>'





class CampaignRecipient(db.Model):
	__tablename__ = 'campaign_recipient'

	id = db.Column(db.Integer, primary_key=True)

	# Campaign and recipient references - Fixed to match database schema
	campaign_id = db.Column(db.Integer, db.ForeignKey('campaigns.id'), nullable=False)
	recipient_id = db.Column(db.Integer, db.ForeignKey('recipients.id'), nullable=False)

	# Email sending status: pending, sent, failed, bounced
	status = db.Column(db.String(50), default='pending')

	# Personalized content (if any)
	personalized_subject = db.Column(db.String(500))
	personalized_body = db.Column(db.Text)

	# Sending details
	sent_at = db.Column(db.DateTime(timezone=True))
	error_message = db.Column(db.Text)

	# Email tracking (if implemented)
	opened_at = db.Column(db.DateTime(timezone=True))
	clicked_at = db.Column(db.DateTime(timezone=True))

	# Relationships
	recipient = db.relationship('Recipient', backref='campaign_recipients')

	# Unique constraint to prevent duplicate campaign-recipient pairs
	__table_args__ = (db.UniqueConstraint('campaign_id', 'recipient_id', name='unique_campaign_recipient'),)

class CampaignLog(db.Model):
	__tablename__ = 'campaign_log'

	id = db.Column(db.Integer, primary_key=True)

	# Campaign reference
	campaign_id = db.Column(db.Integer, db.ForeignKey('campaigns.id'), nullable=False)

	# Log details
	log_type = db.Column(db.String(50), nullable=False)  # info, warning, error, success
	message = db.Column(db.Text, nullable=False)
	details = db.Column(db.Text)  # Additional details as JSON

	# Timestamp
	created_at = db.Column(db.DateTime(timezone=True), default=func.now())

class EmailTemplate(db.Model):
	"""Email Template Model"""
	__tablename__ = 'email_template'

	id = db.Column(db.Integer, primary_key=True)
	name = db.Column(db.String(200), nullable=False)
	description = db.Column(db.Text)

	# Template content
	subject_template = db.Column(db.String(500), nullable=False)
	body_template = db.Column(db.Text, nullable=False)

	# Template type: html, text
	template_type = db.Column(db.String(20), default='html')

	# Available variables for personalization
	available_variables = db.Column(db.Text)  # JSON string of available variables

	# Timestamps
	created_at = db.Column(db.DateTime(timezone=True), default=func.now())
	updated_at = db.Column(db.DateTime(timezone=True), default=func.now(), onupdate=func.now())

	def get_available_variables(self):
		"""Get available variables as list"""
		if self.available_variables:
			try:
				return json.loads(self.available_variables)
			except:
				return []
		return []

	def set_available_variables(self, variables_list):
		"""Set available variables from list"""
		self.available_variables = json.dumps(variables_list) if variables_list else None

# Spam Check Results Model
class SpamCheckResult(db.Model):
	id = db.Column(db.Integer, primary_key=True)
	campaign_id = db.Column(db.Integer, db.ForeignKey('campaigns.id'))

	# Spam analysis results
	spam_score = db.Column(db.Float, default=0.0)
	spam_probability = db.Column(db.Float, default=0.0)

	# Detailed analysis
	subject_issues = db.Column(db.Text)  # JSON array of issues
	body_issues = db.Column(db.Text)    # JSON array of issues
	recommendations = db.Column(db.Text) # JSON array of recommendations

	# Check details
	checked_at = db.Column(db.DateTime(timezone=True), default=func.now())
	check_passed = db.Column(db.Boolean, default=True)

	def get_subject_issues(self):
		return json.loads(self.subject_issues) if self.subject_issues else []

	def get_body_issues(self):
		return json.loads(self.body_issues) if self.body_issues else []

	def get_recommendations(self):
		return json.loads(self.recommendations) if self.recommendations else []

