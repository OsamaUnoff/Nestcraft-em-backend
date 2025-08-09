import smtplib
import time
import threading
from datetime import datetime, timedelta
from email.message import EmailMessage
import ssl
import re
import json
from flask import current_app
from . import db
from .models import BulkCampaign, CampaignRecipient, CampaignLog, Recipient, User, Connection
from .pages import use_smtp
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class BulkMailer:
    """Main class for handling bulk email operations"""
    
    def __init__(self):
        self.active_campaigns = {}  # Track active sending campaigns
        
    def create_campaign(self, name, subject, body, sender_email, sender_name=None, 
                       recipient_list_ids=None, scheduled_time=None, 
                       delay_between_emails=0, batch_size=50, batch_delay=300, user_id=1):
        """Create a new bulk email campaign"""
        try:
            campaign = BulkCampaign(
                name=name,
                subject=subject,
                body=body,
                sender_email=sender_email,
                sender_name=sender_name,
                send_immediately=scheduled_time is None,
                scheduled_time=scheduled_time,
                delay_between_emails=delay_between_emails,
                batch_size=batch_size,
                batch_delay=batch_delay,
                user_id=user_id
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
                    
                    # Start new batch if needed
                    if emails_in_batch == 0:
                        batch_count += 1
                        self.log_campaign_event(campaign_id, 'info', f'Starting batch {batch_count}')
                    
                    # Send individual email
                    success = self._send_individual_email(campaign, campaign_recipient)
                    
                    if success:
                        campaign.emails_sent += 1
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
                
                # Complete campaign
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
            
            # Get SMTP connection
            connection = Connection.query.first()
            smtp = use_smtp(connection.smtp_port, campaign.sender_email)
            
            if isinstance(smtp, str):  # Error occurred
                campaign_recipient.status = 'failed'
                campaign_recipient.error_message = smtp
                return False
            
            # Send email
            smtp.sendmail(campaign.sender_email, recipient.email, message.as_string())
            smtp.quit()
            
            # Update status
            campaign_recipient.status = 'sent'
            campaign_recipient.sent_at = datetime.utcnow()
            
            return True
            
        except Exception as e:
            logger.error(f"Error sending email to {recipient.email}: {str(e)}")
            campaign_recipient.status = 'failed'
            campaign_recipient.error_message = str(e)
            return False
    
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

# Global instance
bulk_mailer = BulkMailer()
