"""
NestCraft Forms
Authentication and application forms with validation
"""
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, TextAreaField, SelectField, IntegerField, FileField, DateTimeLocalField
from wtforms.validators import DataRequired, Email, Length, EqualTo, ValidationError, Optional, NumberRange
from wtforms.widgets import TextArea
from flask_wtf.file import FileAllowed, FileSize
from app.models import User
import re

# ============================================================================
# AUTHENTICATION FORMS
# ============================================================================

class LoginForm(FlaskForm):
    """User login form"""
    username = StringField('Username or Email', validators=[
        DataRequired(message='Username or email is required'),
        Length(min=3, max=120, message='Username must be between 3 and 120 characters')
    ])
    password = PasswordField('Password', validators=[
        DataRequired(message='Password is required')
    ])
    remember_me = BooleanField('Remember Me')

class RegisterForm(FlaskForm):
    """User registration form"""
    username = StringField('Username', validators=[
        DataRequired(message='Username is required'),
        Length(min=3, max=80, message='Username must be between 3 and 80 characters')
    ])
    email = StringField('Email', validators=[
        DataRequired(message='Email is required'),
        Email(message='Please enter a valid email address'),
        Length(max=120, message='Email must be less than 120 characters')
    ])
    first_name = StringField('First Name', validators=[
        DataRequired(message='First name is required'),
        Length(min=2, max=50, message='First name must be between 2 and 50 characters')
    ])
    last_name = StringField('Last Name', validators=[
        DataRequired(message='Last name is required'),
        Length(min=2, max=50, message='Last name must be between 2 and 50 characters')
    ])
    company = StringField('Company', validators=[
        Optional(),
        Length(max=100, message='Company name must be less than 100 characters')
    ])
    phone = StringField('Phone', validators=[
        Optional(),
        Length(max=20, message='Phone number must be less than 20 characters')
    ])
    password = PasswordField('Password', validators=[
        DataRequired(message='Password is required'),
        Length(min=8, message='Password must be at least 8 characters long')
    ])
    password_confirm = PasswordField('Confirm Password', validators=[
        DataRequired(message='Please confirm your password'),
        EqualTo('password', message='Passwords must match')
    ])
    agree_terms = BooleanField('I agree to the Terms of Service', validators=[
        DataRequired(message='You must agree to the terms of service')
    ])

    def validate_username(self, username):
        """Validate username uniqueness"""
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('Username already exists. Please choose a different one.')
        
        # Check for valid characters
        if not re.match(r'^[a-zA-Z0-9_.-]+$', username.data):
            raise ValidationError('Username can only contain letters, numbers, dots, hyphens, and underscores.')

    def validate_email(self, email):
        """Validate email uniqueness"""
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('Email already registered. Please use a different email address.')

    def validate_password(self, password):
        """Validate password strength"""
        password_value = password.data
        
        # Check for uppercase letter
        if not re.search(r'[A-Z]', password_value):
            raise ValidationError('Password must contain at least one uppercase letter.')
        
        # Check for lowercase letter
        if not re.search(r'[a-z]', password_value):
            raise ValidationError('Password must contain at least one lowercase letter.')
        
        # Check for digit
        if not re.search(r'\d', password_value):
            raise ValidationError('Password must contain at least one number.')
        
        # Check for special character
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password_value):
            raise ValidationError('Password must contain at least one special character.')

class ForgotPasswordForm(FlaskForm):
    """Forgot password form"""
    email = StringField('Email', validators=[
        DataRequired(message='Email is required'),
        Email(message='Please enter a valid email address')
    ])

class ResetPasswordForm(FlaskForm):
    """Reset password form"""
    password = PasswordField('New Password', validators=[
        DataRequired(message='Password is required'),
        Length(min=8, message='Password must be at least 8 characters long')
    ])
    password_confirm = PasswordField('Confirm New Password', validators=[
        DataRequired(message='Please confirm your password'),
        EqualTo('password', message='Passwords must match')
    ])

    def validate_password(self, password):
        """Validate password strength"""
        password_value = password.data
        
        # Check for uppercase letter
        if not re.search(r'[A-Z]', password_value):
            raise ValidationError('Password must contain at least one uppercase letter.')
        
        # Check for lowercase letter
        if not re.search(r'[a-z]', password_value):
            raise ValidationError('Password must contain at least one lowercase letter.')
        
        # Check for digit
        if not re.search(r'\d', password_value):
            raise ValidationError('Password must contain at least one number.')
        
        # Check for special character
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password_value):
            raise ValidationError('Password must contain at least one special character.')

# ============================================================================
# SMTP ACCOUNT FORMS
# ============================================================================

class SMTPAccountForm(FlaskForm):
    """SMTP Account configuration form"""
    name = StringField('Account Name', validators=[
        DataRequired(message='Account name is required'),
        Length(min=3, max=100, message='Account name must be between 3 and 100 characters')
    ])
    email = StringField('Email Address', validators=[
        DataRequired(message='Email address is required'),
        Email(message='Please enter a valid email address'),
        Length(max=150, message='Email must be less than 150 characters')
    ])
    password = PasswordField('Email Password', validators=[
        DataRequired(message='Email password is required'),
        Length(min=1, max=255, message='Password is required')
    ])
    smtp_server = StringField('SMTP Server', validators=[
        DataRequired(message='SMTP server is required'),
        Length(min=3, max=150, message='SMTP server must be between 3 and 150 characters')
    ])
    smtp_port = IntegerField('SMTP Port', validators=[
        DataRequired(message='SMTP port is required'),
        NumberRange(min=1, max=65535, message='Port must be between 1 and 65535')
    ], default=587)
    use_tls = BooleanField('Use TLS', default=True)
    use_ssl = BooleanField('Use SSL', default=False)
    is_default = BooleanField('Set as Default Account')

    def __init__(self, *args, **kwargs):
        self.account_id = kwargs.pop('account_id', None)
        super(SMTPAccountForm, self).__init__(*args, **kwargs)

    def validate_email(self, field):
        """Custom validator to check for duplicate emails"""
        from flask_login import current_user
        from app.models import SMTPAccount

        if SMTPAccount.email_exists_for_user(field.data, current_user.id, exclude_id=self.account_id):
            raise ValidationError('This email address is already configured for another SMTP account.')

# ============================================================================
# RECIPIENT FORMS
# ============================================================================

class RecipientListForm(FlaskForm):
    """Recipient list creation/edit form"""
    name = StringField('List Name', validators=[
        DataRequired(message='List name is required'),
        Length(min=3, max=200, message='List name must be between 3 and 200 characters')
    ])
    description = TextAreaField('Description', validators=[
        Length(max=500, message='Description must be less than 500 characters')
    ])

class RecipientForm(FlaskForm):
    """Individual recipient form"""
    email = StringField('Email Address', validators=[
        DataRequired(message='Email address is required'),
        Email(message='Please enter a valid email address'),
        Length(max=150, message='Email must be less than 150 characters')
    ])
    first_name = StringField('First Name', validators=[
        Length(max=100, message='First name must be less than 100 characters')
    ])
    last_name = StringField('Last Name', validators=[
        Length(max=100, message='Last name must be less than 100 characters')
    ])
    company = StringField('Company', validators=[
        Length(max=200, message='Company must be less than 200 characters')
    ])
    phone = StringField('Phone', validators=[
        Length(max=20, message='Phone must be less than 20 characters')
    ])

class EmailListUploadForm(FlaskForm):
    """Email list upload form"""
    file = FileField('Email List File', validators=[
        DataRequired(message='Please select a file to upload')
    ])
    file_format = SelectField('File Format', choices=[
        ('csv', 'CSV (Comma Separated)'),
        ('txt', 'Text (One email per line)'),
        ('excel', 'Excel (.xlsx)')
    ], default='csv')
    has_headers = BooleanField('File has headers', default=True)

    # Field selection checkboxes
    include_email = BooleanField('Include Email', default=True, description='Email address (required)')
    include_first_name = BooleanField('Include First Name', default=True, description='First name of recipient')
    include_last_name = BooleanField('Include Last Name', default=True, description='Last name of recipient')
    include_company = BooleanField('Include Company', default=False, description='Company/organization name')
    include_phone = BooleanField('Include Phone', default=False, description='Phone number')

    # Column mapping for CSV/Excel
    email_column = StringField('Email Column', default='email')
    first_name_column = StringField('First Name Column', default='first_name')
    last_name_column = StringField('Last Name Column', default='last_name')
    company_column = StringField('Company Column', default='company')
    phone_column = StringField('Phone Column', default='phone')

    def validate_include_email(self, field):
        """Email field is always required"""
        if not field.data:
            raise ValidationError('Email field must be included - it is required for all recipients.')

# ============================================================================
# CAMPAIGN FORMS
# ============================================================================

class CampaignForm(FlaskForm):
    """Email campaign creation form"""
    name = StringField('Campaign Name', validators=[
        DataRequired(message='Campaign name is required'),
        Length(min=3, max=200, message='Campaign name must be between 3 and 200 characters')
    ])
    subject = StringField('Email Subject', validators=[
        DataRequired(message='Email subject is required'),
        Length(min=3, max=500, message='Subject must be between 3 and 500 characters')
    ])
    body = TextAreaField('Email Body', validators=[
        DataRequired(message='Email body is required'),
        Length(min=10, message='Email body must be at least 10 characters long')
    ], widget=TextArea())
    smtp_account_id = SelectField('SMTP Account', validators=[
        DataRequired(message='Please select an SMTP account')
    ], coerce=int)
    recipient_list_id = SelectField('Recipient List', validators=[
        DataRequired(message='Please select a recipient list')
    ], coerce=int)
    content_type = SelectField('Content Type', choices=[
        ('html', 'HTML'),
        ('text', 'Plain Text')
    ], default='html')

    # Delay settings
    delay_between_emails = IntegerField('Delay Between Emails (seconds)', validators=[
        DataRequired(message='Delay is required'),
        NumberRange(min=1, max=3600, message='Delay must be between 1 and 3600 seconds')
    ], default=5)
    delay_variation = IntegerField('Delay Variation (±seconds)', validators=[
        Optional(),
        NumberRange(min=0, max=300, message='Variation must be between 0 and 300 seconds')
    ], default=2)

    batch_size = IntegerField('Batch Size', validators=[
        Optional(),
        NumberRange(min=1, max=1000, message='Batch size must be between 1 and 1000')
    ], default=50)

    # Scheduling
    send_immediately = BooleanField('Send Immediately', default=True)
    scheduled_at = DateTimeLocalField('Schedule For', validators=[Optional()])

class SingleEmailForm(FlaskForm):
    """Single email sending form"""
    to_email = StringField('To Email', validators=[
        DataRequired(message='Recipient email is required'),
        Email(message='Please enter a valid email address')
    ])
    to_name = StringField('To Name', validators=[
        Optional(),
        Length(max=150, message='Name must be less than 150 characters')
    ])
    subject = StringField('Subject', validators=[
        DataRequired(message='Subject is required'),
        Length(min=3, max=500, message='Subject must be between 3 and 500 characters')
    ])
    body = TextAreaField('Message', validators=[
        DataRequired(message='Message is required'),
        Length(min=10, message='Message must be at least 10 characters long')
    ], widget=TextArea())
    smtp_account_id = SelectField('SMTP Account', validators=[
        DataRequired(message='Please select an SMTP account')
    ], coerce=int)

# ============================================================================
# RECIPIENT FORMS
# ============================================================================

class RecipientListForm(FlaskForm):
    """Recipient list creation form"""
    name = StringField('List Name', validators=[
        DataRequired(message='List name is required'),
        Length(min=3, max=200, message='List name must be between 3 and 200 characters')
    ])
    description = TextAreaField('Description', validators=[
        Optional(),
        Length(max=1000, message='Description must be less than 1000 characters')
    ])

class CSVUploadForm(FlaskForm):
    """CSV file upload form"""
    csv_file = FileField('CSV File', validators=[
        DataRequired(message='Please select a CSV file'),
        FileAllowed(['csv'], 'Only CSV files are allowed'),
        FileSize(max_size=16777216, message='File size must be less than 16MB')
    ])
    recipient_list_id = SelectField('Recipient List', validators=[
        DataRequired(message='Please select a recipient list')
    ], coerce=int)

# ============================================================================
# TEMPLATE FORMS
# ============================================================================

class EmailTemplateForm(FlaskForm):
    """Email template creation form"""
    name = StringField('Template Name', validators=[
        DataRequired(message='Template name is required'),
        Length(min=3, max=200, message='Template name must be between 3 and 200 characters')
    ])
    description = TextAreaField('Description', validators=[
        Optional(),
        Length(max=1000, message='Description must be less than 1000 characters')
    ])
    subject_template = StringField('Subject Template', validators=[
        DataRequired(message='Subject template is required'),
        Length(min=3, max=500, message='Subject must be between 3 and 500 characters')
    ])
    body_template = TextAreaField('Body Template', validators=[
        DataRequired(message='Body template is required'),
        Length(min=10, message='Body template must be at least 10 characters long')
    ], widget=TextArea())
    template_type = SelectField('Template Type', choices=[
        ('html', 'HTML'),
        ('text', 'Plain Text')
    ], default='html')
    category = SelectField('Category', choices=[
        ('custom', 'Custom'),
        ('newsletter', 'Newsletter'),
        ('promotional', 'Promotional'),
        ('transactional', 'Transactional')
    ], default='custom')

# ============================================================================
# PROFILE FORMS
# ============================================================================

class ProfileForm(FlaskForm):
    """User profile update form"""
    first_name = StringField('First Name', validators=[
        DataRequired(message='First name is required'),
        Length(min=2, max=50, message='First name must be between 2 and 50 characters')
    ])
    last_name = StringField('Last Name', validators=[
        DataRequired(message='Last name is required'),
        Length(min=2, max=50, message='Last name must be between 2 and 50 characters')
    ])
    company = StringField('Company', validators=[
        Optional(),
        Length(max=100, message='Company name must be less than 100 characters')
    ])
    phone = StringField('Phone', validators=[
        Optional(),
        Length(max=20, message='Phone number must be less than 20 characters')
    ])

class ChangePasswordForm(FlaskForm):
    """Change password form"""
    current_password = PasswordField('Current Password', validators=[
        DataRequired(message='Current password is required')
    ])
    new_password = PasswordField('New Password', validators=[
        DataRequired(message='New password is required'),
        Length(min=8, message='Password must be at least 8 characters long')
    ])
    confirm_password = PasswordField('Confirm New Password', validators=[
        DataRequired(message='Please confirm your new password'),
        EqualTo('new_password', message='Passwords must match')
    ])

    def validate_new_password(self, new_password):
        """Validate password strength"""
        password_value = new_password.data
        
        # Check for uppercase letter
        if not re.search(r'[A-Z]', password_value):
            raise ValidationError('Password must contain at least one uppercase letter.')
        
        # Check for lowercase letter
        if not re.search(r'[a-z]', password_value):
            raise ValidationError('Password must contain at least one lowercase letter.')
        
        # Check for digit
        if not re.search(r'\d', password_value):
            raise ValidationError('Password must contain at least one number.')
        
        # Check for special character
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password_value):
            raise ValidationError('Password must contain at least one special character.')
