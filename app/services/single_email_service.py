"""
Single Email Service
Handles sending individual emails using SMTP accounts
"""

import logging
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime, timezone
from app.database import db

logger = logging.getLogger(__name__)

class SingleEmailService:
    """Service for sending individual emails"""
    
    def __init__(self):
        self.logger = logger
    
    def send_email(self, email_record):
        """
        Send a single email using the configured SMTP account

        Args:
            email_record: StandaloneEmail model instance
            
        Returns:
            tuple: (success: bool, error_message: str)
        """
        try:
            # Mark email as sending
            email_record.mark_as_sending()
            db.session.commit()
            
            self.logger.info(f"Starting to send email {email_record.id} to {email_record.recipient_email}")
            
            # Get SMTP account
            smtp_account = email_record.smtp_account
            if not smtp_account:
                error_msg = "SMTP account not found"
                self.logger.error(f"Email {email_record.id}: {error_msg}")
                email_record.mark_as_failed(error_msg)
                db.session.commit()
                return False, error_msg
            
            # Create email message
            message = self._create_email_message(email_record)
            
            # Send email based on provider
            success, error_message = self._send_via_smtp(email_record, smtp_account, message)
            
            if success:
                email_record.mark_as_sent()
                self.logger.info(f"Email {email_record.id} sent successfully to {email_record.recipient_email}")
            else:
                email_record.mark_as_failed(error_message)
                self.logger.error(f"Email {email_record.id} failed to send: {error_message}")
            
            db.session.commit()
            return success, error_message
            
        except Exception as e:
            error_message = f"Unexpected error sending email: {str(e)}"
            self.logger.error(f"Email {email_record.id}: {error_message}")
            
            try:
                email_record.mark_as_failed(error_message)
                db.session.commit()
            except Exception as db_error:
                self.logger.error(f"Failed to update email status: {str(db_error)}")
            
            return False, error_message
    
    def _create_email_message(self, email_record):
        """Create email message with proper headers"""
        message = MIMEMultipart('alternative')
        
        # Set headers
        message['From'] = f"{email_record.from_name} <{email_record.from_email}>"
        message['To'] = f"{email_record.recipient_name} <{email_record.recipient_email}>" if email_record.recipient_name else email_record.recipient_email
        message['Subject'] = email_record.subject
        
        if email_record.reply_to:
            message['Reply-To'] = email_record.reply_to
        
        # Add tracking headers
        message['X-Email-ID'] = str(email_record.id)
        message['X-Tracking-ID'] = email_record.tracking_id
        message['X-Priority'] = self._get_priority_header(email_record.priority)
        
        # Create HTML and text versions
        html_body = self._create_html_body(email_record)
        text_body = self._create_text_body(email_record)
        
        # Attach text and HTML versions
        text_part = MIMEText(text_body, 'plain', 'utf-8')
        html_part = MIMEText(html_body, 'html', 'utf-8')
        
        message.attach(text_part)
        message.attach(html_part)
        
        return message
    
    def _create_html_body(self, email_record):
        """Create HTML version of email body with tracking"""
        # Basic HTML wrapper
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>{email_record.subject}</title>
        </head>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                {email_record.body}
            </div>
            
            <!-- Tracking pixel -->
            <img src="http://127.0.0.1:5000/api/single-emails/track/open/{email_record.tracking_id}" 
                 width="1" height="1" style="display:none;" alt="">
        </body>
        </html>
        """
        
        return html_body
    
    def _create_text_body(self, email_record):
        """Create plain text version of email body"""
        # Strip HTML tags for text version (basic implementation)
        import re
        text_body = re.sub(r'<[^>]+>', '', email_record.body)
        text_body = text_body.replace('&nbsp;', ' ')
        text_body = text_body.replace('&amp;', '&')
        text_body = text_body.replace('&lt;', '<')
        text_body = text_body.replace('&gt;', '>')
        
        return text_body.strip()
    
    def _get_priority_header(self, priority):
        """Get email priority header value"""
        priority_map = {
            'low': '5',
            'normal': '3',
            'high': '1'
        }
        return priority_map.get(priority, '3')
    
    def _send_via_smtp(self, email_record, smtp_account, message):
        """Send email via SMTP"""
        try:
            # Create SMTP connection
            if smtp_account.use_tls:
                # Use TLS (STARTTLS)
                server = smtplib.SMTP(smtp_account.smtp_server, smtp_account.smtp_port)
                server.starttls(context=ssl.create_default_context())
            else:
                # Use SSL
                context = ssl.create_default_context()
                server = smtplib.SMTP_SSL(smtp_account.smtp_server, smtp_account.smtp_port, context=context)
            
            # Login to SMTP server
            server.login(smtp_account.username, smtp_account.get_password())
            
            # Send email using send_message for better Unicode support
            server.send_message(message)
            
            # Close connection
            server.quit()
            
            return True, None
            
        except smtplib.SMTPAuthenticationError as e:
            error_msg = f"SMTP authentication failed: {str(e)}"
            return False, error_msg
            
        except smtplib.SMTPRecipientsRefused as e:
            error_msg = f"Recipient refused: {str(e)}"
            return False, error_msg
            
        except smtplib.SMTPSenderRefused as e:
            error_msg = f"Sender refused: {str(e)}"
            return False, error_msg
            
        except smtplib.SMTPDataError as e:
            error_msg = f"SMTP data error: {str(e)}"
            return False, error_msg
            
        except smtplib.SMTPConnectError as e:
            error_msg = f"SMTP connection error: {str(e)}"
            return False, error_msg
            
        except smtplib.SMTPServerDisconnected as e:
            error_msg = f"SMTP server disconnected: {str(e)}"
            return False, error_msg
            
        except Exception as e:
            error_msg = f"SMTP error: {str(e)}"
            return False, error_msg
    
    def validate_email_data(self, data):
        """Validate email data before sending"""
        errors = []
        
        # Required fields
        required_fields = ['recipient_email', 'subject', 'body', 'smtp_account_id']
        for field in required_fields:
            if not data.get(field):
                errors.append(f'{field} is required')
        
        # Email format validation
        if data.get('recipient_email'):
            import re
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            if not re.match(email_pattern, data['recipient_email']):
                errors.append('Invalid recipient email format')
        
        # Subject length
        if data.get('subject') and len(data['subject']) > 255:
            errors.append('Subject too long (max 255 characters)')
        
        # Body length (reasonable limit)
        if data.get('body') and len(data['body']) > 1000000:  # 1MB
            errors.append('Email body too long (max 1MB)')
        
        return errors
    
    def get_smtp_test_result(self, smtp_account):
        """Test SMTP connection"""
        try:
            if smtp_account.use_tls:
                server = smtplib.SMTP(smtp_account.smtp_server, smtp_account.smtp_port)
                server.starttls(context=ssl.create_default_context())
            else:
                context = ssl.create_default_context()
                server = smtplib.SMTP_SSL(smtp_account.smtp_server, smtp_account.smtp_port, context=context)
            
            server.login(smtp_account.username, smtp_account.get_password())
            server.quit()
            
            return True, "SMTP connection successful"
            
        except Exception as e:
            return False, f"SMTP connection failed: {str(e)}"
