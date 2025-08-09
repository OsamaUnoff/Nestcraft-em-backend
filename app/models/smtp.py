"""
SMTP Models
Handles SMTP account and connection management
"""

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

# Import the shared db instance
from app.database import db

class SMTPAccount(db.Model):
    """SMTP Email Account Configuration - Enhanced"""
    __tablename__ = 'smtp_accounts'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)  # User who owns this account
    name = db.Column(db.String(100), nullable=False)  # Account display name
    email = db.Column(db.String(120), nullable=False)  # Email address
    smtp_server = db.Column(db.String(255), nullable=False)  # SMTP server
    smtp_port = db.Column(db.Integer, nullable=False, default=587)  # SMTP port
    username = db.Column(db.String(255), nullable=False)  # SMTP username
    password = db.Column(db.String(255), nullable=False)  # Email password (encrypted)
    use_tls = db.Column(db.Boolean, default=True)  # Use TLS encryption
    use_ssl = db.Column(db.Boolean, default=False)  # Use SSL encryption
    is_active = db.Column(db.Boolean, default=True)  # Account is active
    is_default = db.Column(db.Boolean, default=False)  # Default account for user

    provider = db.Column(db.String(50))  # Email provider (Gmail, Outlook, Yahoo, Custom, etc.)
    daily_limit = db.Column(db.Integer, default=500)  # Daily email limit
    hourly_limit = db.Column(db.Integer, default=50)  # Hourly email limit

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = db.relationship('User', backref='smtp_accounts')

    def set_password(self, password):
        """Encrypt and store password"""
        from cryptography.fernet import Fernet
        from flask import current_app
        import base64
        import hashlib

        # Get encryption key from config
        key = current_app.config.get('SMTP_ENCRYPTION_KEY', 'NestCraft-SMTP-Encryption-Key-2024')

        # Generate Fernet key from our key
        fernet_key = base64.urlsafe_b64encode(hashlib.sha256(key.encode()).digest())

        f = Fernet(fernet_key)
        self.password = f.encrypt(password.encode()).decode()

    def get_password(self):
        """Decrypt and return password"""
        from cryptography.fernet import Fernet
        from flask import current_app
        import base64
        import hashlib

        # Get encryption key from config
        key = current_app.config.get('SMTP_ENCRYPTION_KEY', 'NestCraft-SMTP-Encryption-Key-2024')

        try:
            # Generate Fernet key from our key
            fernet_key = base64.urlsafe_b64encode(hashlib.sha256(key.encode()).digest())
            f = Fernet(fernet_key)
            return f.decrypt(self.password.encode()).decode()
        except Exception as e:
            # Fallback for unencrypted passwords or decryption errors
            print(f"Password decryption failed: {e}")
            return self.password

    def test_connection(self):
        """Test SMTP connection"""
        import smtplib
        import ssl
        import socket

        try:
            # Create SSL context for better compatibility
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE

            # Get decrypted password
            password = self.get_password()

            # Use default timeout if connection_timeout attribute doesn't exist
            timeout = getattr(self, 'connection_timeout', 30)

            if self.use_ssl:
                # SSL connection (usually port 465)
                server = smtplib.SMTP_SSL(self.smtp_server, self.smtp_port, context=context, timeout=timeout)
            else:
                # Regular connection with optional TLS
                server = smtplib.SMTP(self.smtp_server, self.smtp_port, timeout=timeout)
                if self.use_tls:
                    server.starttls(context=context)

            # Login to verify credentials
            server.login(self.email, password)
            server.quit()

            return True, "Connection successful"

        except smtplib.SMTPAuthenticationError:
            return False, "Authentication failed. Please check your email and password."
        except smtplib.SMTPConnectError:
            return False, f"Could not connect to {self.smtp_server}:{self.smtp_port}"
        except smtplib.SMTPServerDisconnected:
            return False, "SMTP server disconnected unexpectedly"
        except socket.timeout:
            return False, "Connection timed out. Please check server and port."
        except socket.gaierror:
            return False, f"Could not resolve hostname: {self.smtp_server}"
        except Exception as e:
            return False, f"Connection failed: {str(e)}"

    def to_dict(self):
        """Convert SMTP account to dictionary"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'name': self.name,
            'email': self.email,
            'smtp_server': self.smtp_server,
            'smtp_port': self.smtp_port,
            'username': self.username,
            'use_tls': self.use_tls,
            'use_ssl': self.use_ssl,
            'is_active': self.is_active,
            'is_default': self.is_default,
            'provider': self.provider,
            'daily_limit': self.daily_limit,
            'hourly_limit': self.hourly_limit,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def update_test_result(self, success, error_message=None):
        """Update connection test results"""
        from datetime import datetime, timezone
        self.last_tested = datetime.now(timezone.utc)
        self.last_test_result = 'success' if success else 'failed'
        self.last_test_error = error_message if not success else None
        db.session.commit()

    def __repr__(self):
        return f'<SMTPAccount {self.name}>'

class Connection(db.Model):
    """SMTP connection tracking"""
    __tablename__ = 'connections'

    id = db.Column(db.Integer, primary_key=True)
    smtp_account_id = db.Column(db.Integer, db.ForeignKey('smtp_accounts.id'), nullable=False)
    status = db.Column(db.String(20), default='idle')  # idle, connected, failed
    last_connected = db.Column(db.DateTime)
    last_error = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    smtp_account = db.relationship('SMTPAccount', backref='connections')

    def __repr__(self):
        return f'<Connection {self.smtp_account_id}:{self.status}>' 