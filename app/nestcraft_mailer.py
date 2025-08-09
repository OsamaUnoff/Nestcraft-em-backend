import smtplib
import time
import threading
from datetime import datetime, timedelta, date
from email.message import EmailMessage
import ssl
import re
import json
from flask import current_app
from . import db
from .models import (BulkCampaign, CampaignRecipient, CampaignLog, Recipient,
                     Connection, EmailLimits, Settings, SMTPAccount, SingleEmail)
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class NestCraftMailer:
    """Professional email marketing system for NestCraft"""
    
    def __init__(self):
        self.active_campaigns = {}  # Track active sending campaigns
        
    def create_campaign(self, name, subject, body, sender_email, sender_name=None,
                       recipient_list_ids=None, scheduled_time=None,
                       delay_between_emails=0, batch_size=50, batch_delay=300,
                       spam_score=0.0, spam_passed=True, spam_issues=None, smtp_account_id=None):
        """Create a new bulk email campaign"""
        try:
            campaign = BulkCampaign(
                name=name,
                subject=subject,
                body=body,
                sender_email=sender_email,
                sender_name=sender_name or "NestCraft Mailer",
                smtp_account_id=smtp_account_id,
                send_immediately=scheduled_time is None,
                scheduled_time=scheduled_time,
                delay_between_emails=delay_between_emails,
                batch_size=batch_size,
                batch_delay=batch_delay,
                spam_score=spam_score,
                spam_check_passed=spam_passed,
                spam_issues=spam_issues
            )
            
            db.session.add(campaign)
            db.session.commit()
            
            # Add recipients to campaign
            if recipient_list_ids:
                self.add_recipients_to_campaign(campaign.id, recipient_list_ids)
            
            self.log_campaign_event(campaign.id, 'info', f'Campaign "{name}" created successfully')
            return campaign
            
        except Exception as e:
            logger.error(f"Error creating campaign: {str(e)}")
            db.session.rollback()
            raise
    
    def add_recipients_to_campaign(self, campaign_id, recipient_list_ids):
        """Add recipients from specified lists to a campaign"""
        try:
            campaign = BulkCampaign.query.get(campaign_id)
            if not campaign:
                raise ValueError("Campaign not found")
            
            total_added = 0
            for list_id in recipient_list_ids:
                recipients = Recipient.query.filter_by(
                    list_id=list_id, 
                    status='active'
                ).all()
                
                for recipient in recipients:
                    # Check if recipient already exists in campaign
                    existing = CampaignRecipient.query.filter_by(
                        campaign_id=campaign_id,
                        recipient_id=recipient.id
                    ).first()
                    
                    if not existing:
                        campaign_recipient = CampaignRecipient(
                            campaign_id=campaign_id,
                            recipient_id=recipient.id
                        )
                        db.session.add(campaign_recipient)
                        total_added += 1
            
            # Update campaign total recipients
            campaign.total_recipients = total_added
            db.session.commit()
            
            self.log_campaign_event(campaign_id, 'info', f'Added {total_added} recipients to campaign')
            return total_added
            
        except Exception as e:
            logger.error(f"Error adding recipients to campaign: {str(e)}")
            db.session.rollback()
            raise
    
    def start_campaign(self, campaign_id):
        """Start sending a campaign"""
        try:
            campaign = BulkCampaign.query.get(campaign_id)
            if not campaign:
                raise ValueError("Campaign not found")
            
            if campaign.status not in ['draft', 'paused']:
                raise ValueError(f"Cannot start campaign with status: {campaign.status}")
            
            # Check spam status
            if not campaign.spam_check_passed:
                raise ValueError("Campaign failed spam check and cannot be started")
            
            # Check email limits
            if not self._check_email_limits(campaign.total_recipients):
                raise ValueError("Email sending limits exceeded")
            
            # Check if scheduled for future
            if campaign.scheduled_time and campaign.scheduled_time > datetime.utcnow():
                campaign.status = 'scheduled'
                db.session.commit()
                self.log_campaign_event(campaign_id, 'info', 
                                      f'Campaign scheduled for {campaign.scheduled_time}')
                return
            
            # Start sending immediately
            campaign.status = 'sending'
            campaign.started_at = datetime.utcnow()
            db.session.commit()
            
            # Start sending in background thread
            thread = threading.Thread(target=self._send_campaign_emails, args=(campaign_id,))
            thread.daemon = True
            thread.start()
            
            self.active_campaigns[campaign_id] = thread
            self.log_campaign_event(campaign_id, 'info', 'Campaign sending started')
            
        except Exception as e:
            logger.error(f"Error starting campaign: {str(e)}")
            raise
    
    def _check_email_limits(self, email_count):
        """Check if sending email_count emails would exceed limits"""
        try:
            settings = Settings.query.first()
            if not settings:
                return True  # No limits set
            
            today = date.today()
            current_hour = datetime.now().hour
            
            # Check daily limit
            daily_limit = EmailLimits.query.filter_by(date=today).first()
            daily_sent = daily_limit.emails_sent if daily_limit else 0
            
            if daily_sent + email_count > settings.daily_email_limit:
                return False
            
            # Check hourly limit
            hourly_limit = EmailLimits.query.filter_by(
                date=today, 
                hour=current_hour
            ).first()
            hourly_sent = hourly_limit.emails_sent if hourly_limit else 0
            
            if hourly_sent + email_count > settings.hourly_email_limit:
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking email limits: {str(e)}")
            return False
    
    def _update_email_limits(self, count=1):
        """Update email sending counters"""
        try:
            today = date.today()
            current_hour = datetime.now().hour
            
            # Update daily counter
            daily_limit = EmailLimits.query.filter_by(date=today).first()
            if not daily_limit:
                daily_limit = EmailLimits(date=today, emails_sent=0)
                db.session.add(daily_limit)
            daily_limit.emails_sent += count
            
            # Update hourly counter
            hourly_limit = EmailLimits.query.filter_by(
                date=today, 
                hour=current_hour
            ).first()
            if not hourly_limit:
                hourly_limit = EmailLimits(
                    date=today, 
                    hour=current_hour, 
                    emails_sent=0
                )
                db.session.add(hourly_limit)
            hourly_limit.emails_sent += count
            
            db.session.commit()
            
        except Exception as e:
            logger.error(f"Error updating email limits: {str(e)}")
    
    def _send_campaign_emails(self, campaign_id):
        """Send emails for a campaign (runs in background thread)"""
        try:
            with current_app.app_context():
                campaign = BulkCampaign.query.get(campaign_id)
                if not campaign:
                    return
                
                # Get pending recipients
                pending_recipients = CampaignRecipient.query.filter_by(
                    campaign_id=campaign_id,
                    status='pending'
                ).all()
                
                if not pending_recipients:
                    self._complete_campaign(campaign_id)
                    return
                
                # Setup SMTP connection
                connection = Connection.query.first()
                if not connection:
                    self.log_campaign_event(campaign_id, 'error', 'No SMTP connection configured')
                    return
                
                # Send emails in batches
                batch_count = 0
                emails_in_batch = 0
                
                for campaign_recipient in pending_recipients:
                    # Check if campaign is still active
                    campaign = BulkCampaign.query.get(campaign_id)
                    if campaign.status != 'sending':
                        break
                    
                    # Check email limits before sending
                    if not self._check_email_limits(1):
                        self.log_campaign_event(campaign_id, 'warning', 'Email limits reached, pausing campaign')
                        campaign.status = 'paused'
                        db.session.commit()
                        break
                    
                    # Start new batch if needed
                    if emails_in_batch == 0:
                        batch_count += 1
                        self.log_campaign_event(campaign_id, 'info', f'Starting batch {batch_count}')
                    
                    # Send individual email
                    success = self._send_individual_email(campaign, campaign_recipient)
                    
                    if success:
                        campaign.emails_sent += 1
                        self._update_email_limits(1)
                    else:
                        campaign.emails_failed += 1
                    
                    emails_in_batch += 1
                    
                    # Delay between emails
                    if campaign.delay_between_emails > 0:
                        time.sleep(campaign.delay_between_emails)
                    
                    # Check if batch is complete
                    if emails_in_batch >= campaign.batch_size:
                        emails_in_batch = 0
                        db.session.commit()
                        
                        # Delay between batches
                        if campaign.batch_delay > 0:
                            self.log_campaign_event(campaign_id, 'info', 
                                                  f'Batch {batch_count} complete. Waiting {campaign.batch_delay} seconds...')
                            time.sleep(campaign.batch_delay)
                
                # Complete campaign if all emails processed
                if campaign.status == 'sending':
                    self._complete_campaign(campaign_id)
                
        except Exception as e:
            logger.error(f"Error in campaign sending thread: {str(e)}")
            self.log_campaign_event(campaign_id, 'error', f'Campaign sending failed: {str(e)}')
    
    def _send_individual_email(self, campaign, campaign_recipient):
        """Send a single email"""
        try:
            recipient = campaign_recipient.recipient
            
            # Personalize content
            subject = self._personalize_content(campaign.subject, recipient)
            body = self._personalize_content(campaign.body, recipient)
            
            # Create email message
            message = EmailMessage()
            message["To"] = recipient.email
            message["From"] = f"{campaign.sender_name} <{campaign.sender_email}>" if campaign.sender_name else campaign.sender_email
            message["Subject"] = subject
            message.set_content(body)
            
            # Get SMTP account from campaign
            smtp_account = campaign.smtp_account
            if not smtp_account or not smtp_account.is_active:
                campaign_recipient.status = 'failed'
                campaign_recipient.error_message = "SMTP account not found or inactive"
                return False

            # Send email using SMTP account
            try:
                if smtp_account.use_ssl:
                    server = smtplib.SMTP_SSL(smtp_account.smtp_server, smtp_account.smtp_port)
                else:
                    server = smtplib.SMTP(smtp_account.smtp_server, smtp_account.smtp_port)
                    if smtp_account.use_tls:
                        server.starttls()

                server.login(smtp_account.email, smtp_account.get_password())
                server.send_message(message)
                server.quit()

            except Exception as e:
                campaign_recipient.status = 'failed'
                campaign_recipient.error_message = str(e)
                return False
            
            # Update status
            campaign_recipient.status = 'sent'
            campaign_recipient.sent_at = datetime.utcnow()
            
            return True
            
        except Exception as e:
            logger.error(f"Error sending email to {recipient.email}: {str(e)}")
            campaign_recipient.status = 'failed'
            campaign_recipient.error_message = str(e)
            return False
    
    def _get_smtp_connection(self, connection, sender_email):
        """Get SMTP connection"""
        try:
            if connection.smtp_port == 465:
                smtp = smtplib.SMTP_SSL(connection.outgoing_hostname, connection.smtp_port)
            else:
                smtp = smtplib.SMTP(connection.outgoing_hostname, connection.smtp_port)
                smtp.starttls(context=ssl.create_default_context())
            
            # For now, we'll use a placeholder password
            # In production, this should be properly configured
            smtp.login(sender_email, "your_email_password")
            return smtp
            
        except Exception as e:
            logger.error(f"SMTP connection failed: {str(e)}")
            return "SMTP Connection Failed"
    
    def _personalize_content(self, content, recipient):
        """Personalize email content with recipient data"""
        try:
            # Basic personalization
            content = content.replace('{{first_name}}', recipient.first_name or '')
            content = content.replace('{{last_name}}', recipient.last_name or '')
            content = content.replace('{{email}}', recipient.email or '')
            
            # Custom fields personalization
            custom_fields = recipient.get_custom_fields()
            for field, value in custom_fields.items():
                content = content.replace(f'{{{{{field}}}}}', str(value))
            
            return content
            
        except Exception as e:
            logger.error(f"Error personalizing content: {str(e)}")
            return content
    
    def _complete_campaign(self, campaign_id):
        """Mark campaign as completed"""
        try:
            campaign = BulkCampaign.query.get(campaign_id)
            if campaign:
                campaign.status = 'completed'
                campaign.completed_at = datetime.utcnow()
                db.session.commit()
                
                # Remove from active campaigns
                if campaign_id in self.active_campaigns:
                    del self.active_campaigns[campaign_id]
                
                self.log_campaign_event(campaign_id, 'success', 
                                      f'Campaign completed. Sent: {campaign.emails_sent}, Failed: {campaign.emails_failed}')
                
        except Exception as e:
            logger.error(f"Error completing campaign: {str(e)}")
    
    def pause_campaign(self, campaign_id):
        """Pause an active campaign"""
        try:
            campaign = BulkCampaign.query.get(campaign_id)
            if not campaign:
                raise ValueError("Campaign not found")
            
            if campaign.status == 'sending':
                campaign.status = 'paused'
                db.session.commit()
                self.log_campaign_event(campaign_id, 'info', 'Campaign paused')
            
        except Exception as e:
            logger.error(f"Error pausing campaign: {str(e)}")
            raise
    
    def cancel_campaign(self, campaign_id):
        """Cancel a campaign"""
        try:
            campaign = BulkCampaign.query.get(campaign_id)
            if not campaign:
                raise ValueError("Campaign not found")
            
            campaign.status = 'cancelled'
            campaign.completed_at = datetime.utcnow()
            db.session.commit()
            
            # Remove from active campaigns if running
            if campaign_id in self.active_campaigns:
                del self.active_campaigns[campaign_id]
            
            self.log_campaign_event(campaign_id, 'info', 'Campaign cancelled')
            
        except Exception as e:
            logger.error(f"Error cancelling campaign: {str(e)}")
            raise
    
    def log_campaign_event(self, campaign_id, log_type, message, details=None):
        """Log an event for a campaign"""
        try:
            log_entry = CampaignLog(
                campaign_id=campaign_id,
                log_type=log_type,
                message=message,
                details=json.dumps(details) if details else None
            )
            db.session.add(log_entry)
            db.session.commit()
            
        except Exception as e:
            logger.error(f"Error logging campaign event: {str(e)}")

# Single Email Sending Function
def send_single_email_now(single_email_id):
    """Send a single email immediately"""
    try:
        single_email = SingleEmail.query.get(single_email_id)
        if not single_email:
            return False, "Email record not found"

        smtp_account = single_email.smtp_account
        if not smtp_account or not smtp_account.is_active:
            return False, "SMTP account not found or inactive"

        # Create email message
        msg = EmailMessage()
        msg['Subject'] = single_email.subject
        msg['From'] = f"{smtp_account.email}"
        msg['To'] = single_email.to_email

        # Set content
        msg.set_content(single_email.body, subtype='html')

        # Send email
        try:
            if smtp_account.use_ssl:
                server = smtplib.SMTP_SSL(smtp_account.smtp_server, smtp_account.smtp_port)
            else:
                server = smtplib.SMTP(smtp_account.smtp_server, smtp_account.smtp_port)
                if smtp_account.use_tls:
                    server.starttls()

            server.login(smtp_account.email, smtp_account.password)
            server.send_message(msg)
            server.quit()

            # Update email status
            single_email.status = 'sent'
            single_email.sent_at = datetime.now()
            db.session.commit()

            logger.info(f"Single email sent successfully to {single_email.to_email}")
            return True, "Email sent successfully"

        except Exception as e:
            # Update email status with error
            single_email.status = 'failed'
            single_email.error_message = str(e)
            db.session.commit()

            logger.error(f"Failed to send single email to {single_email.to_email}: {str(e)}")
            return False, str(e)

    except Exception as e:
        logger.error(f"Error in send_single_email_now: {str(e)}")
        return False, str(e)

# Global instance
nestcraft_mailer = NestCraftMailer()
