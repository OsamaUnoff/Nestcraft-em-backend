"""
SMTP Service
Handles SMTP operations and email sending
"""

import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import logging

logger = logging.getLogger(__name__)

class SMTPService:
    """Service for SMTP operations"""
    
    def __init__(self):
        self.connection = None
    
    def test_connection(self, smtp_account):
        """Test SMTP connection"""
        try:
            # Create SSL context
            context = ssl.create_default_context()
            
            # Connect to server
            if smtp_account.use_tls:
                server = smtplib.SMTP(smtp_account.smtp_server, smtp_account.smtp_port)
                server.starttls(context=context)
            else:
                server = smtplib.SMTP_SSL(smtp_account.smtp_server, smtp_account.smtp_port, context=context)
            
            # Login
            server.login(smtp_account.email, smtp_account.get_password())
            server.quit()
            
            return True, "Connection successful"
            
        except smtplib.SMTPAuthenticationError:
            return False, "Authentication failed. Check email and password."
        except smtplib.SMTPConnectError:
            return False, "Could not connect to SMTP server. Check server and port."
        except smtplib.SMTPServerDisconnected:
            return False, "Server disconnected unexpectedly."
        except Exception as e:
            return False, f"Connection failed: {str(e)}"
    
    def send_email(self, smtp_account, to_email, subject, body, html_body=None, attachments=None):
        """Send email using SMTP account"""
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['From'] = smtp_account.email
            msg['To'] = to_email
            msg['Subject'] = subject
            
            # Add text part
            text_part = MIMEText(body, 'plain')
            msg.attach(text_part)
            
            # Add HTML part if provided
            if html_body:
                html_part = MIMEText(html_body, 'html')
                msg.attach(html_part)
            
            # Add attachments if provided
            if attachments:
                for attachment in attachments:
                    self._add_attachment(msg, attachment)
            
            # Create SSL context
            context = ssl.create_default_context()
            
            # Connect and send
            if smtp_account.use_tls:
                server = smtplib.SMTP(smtp_account.smtp_server, smtp_account.smtp_port)
                server.starttls(context=context)
            else:
                server = smtplib.SMTP_SSL(smtp_account.smtp_server, smtp_account.smtp_port, context=context)
            
            server.login(smtp_account.email, smtp_account.get_password())
            server.send_message(msg)
            server.quit()
            
            return True, "Email sent successfully"
            
        except Exception as e:
            logger.error(f"Failed to send email: {str(e)}")
            return False, f"Failed to send email: {str(e)}"
    
    def send_bulk_emails(self, smtp_account, recipients, subject, body, html_body=None):
        """Send bulk emails"""
        results = []
        successful = 0
        failed = 0
        
        try:
            # Create SSL context
            context = ssl.create_default_context()
            
            # Connect to server
            if smtp_account.use_tls:
                server = smtplib.SMTP(smtp_account.smtp_server, smtp_account.smtp_port)
                server.starttls(context=context)
            else:
                server = smtplib.SMTP_SSL(smtp_account.smtp_server, smtp_account.smtp_port, context=context)
            
            server.login(smtp_account.email, smtp_account.get_password())
            
            for recipient in recipients:
                try:
                    # Create message for each recipient
                    msg = MIMEMultipart('alternative')
                    msg['From'] = smtp_account.email
                    msg['To'] = recipient['email']
                    msg['Subject'] = subject
                    
                    # Personalize content if needed
                    personalized_body = self._personalize_content(body, recipient)
                    text_part = MIMEText(personalized_body, 'plain')
                    msg.attach(text_part)
                    
                    if html_body:
                        personalized_html = self._personalize_content(html_body, recipient)
                        html_part = MIMEText(personalized_html, 'html')
                        msg.attach(html_part)
                    
                    # Send email
                    server.send_message(msg)
                    
                    results.append({
                        'email': recipient['email'],
                        'status': 'sent',
                        'message': 'Email sent successfully'
                    })
                    successful += 1
                    
                except Exception as e:
                    results.append({
                        'email': recipient['email'],
                        'status': 'failed',
                        'message': str(e)
                    })
                    failed += 1
            
            server.quit()
            
            return {
                'success': True,
                'total': len(recipients),
                'successful': successful,
                'failed': failed,
                'results': results
            }
            
        except Exception as e:
            logger.error(f"Bulk email sending failed: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'total': len(recipients),
                'successful': successful,
                'failed': failed,
                'results': results
            }
    
    def _add_attachment(self, msg, attachment):
        """Add attachment to email message"""
        try:
            with open(attachment['path'], 'rb') as attachment_file:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(attachment_file.read())
            
            encoders.encode_base64(part)
            part.add_header(
                'Content-Disposition',
                f'attachment; filename= {attachment["filename"]}'
            )
            msg.attach(part)
            
        except Exception as e:
            logger.error(f"Failed to add attachment: {str(e)}")
    
    def _personalize_content(self, content, recipient):
        """Personalize email content with recipient data"""
        try:
            # Replace placeholders with recipient data
            personalized = content
            
            # Common personalizations
            if 'name' in recipient:
                personalized = personalized.replace('{{name}}', recipient['name'])
                personalized = personalized.replace('{{first_name}}', recipient['name'].split()[0] if recipient['name'] else '')
            
            if 'email' in recipient:
                personalized = personalized.replace('{{email}}', recipient['email'])
            
            # Replace any other custom fields
            for key, value in recipient.items():
                if isinstance(value, str):
                    personalized = personalized.replace(f'{{{{{key}}}}}', value)
            
            return personalized
            
        except Exception as e:
            logger.error(f"Failed to personalize content: {str(e)}")
            return content
    
    def validate_smtp_settings(self, smtp_server, smtp_port, use_tls=True):
        """Validate SMTP settings"""
        try:
            context = ssl.create_default_context()
            
            if use_tls:
                server = smtplib.SMTP(smtp_server, smtp_port, timeout=10)
                server.starttls(context=context)
            else:
                server = smtplib.SMTP_SSL(smtp_server, smtp_port, context=context, timeout=10)
            
            server.quit()
            return True, "SMTP settings are valid"
            
        except Exception as e:
            return False, f"Invalid SMTP settings: {str(e)}"
