"""
Campaign Service
Handles campaign execution and management
"""

from app.models import BulkCampaign, Recipient, CampaignRecipient, CampaignLog
from app.database import db
from app.services.smtp_service import SMTPService
from datetime import datetime
import logging
import threading

logger = logging.getLogger(__name__)

class CampaignService:
    """Service for campaign management and execution"""
    
    def __init__(self):
        self.smtp_service = SMTPService()
    
    def send_campaign(self, campaign):
        """Send campaign to all recipients"""
        try:
            # Update campaign status
            campaign.status = 'sending'
            campaign.started_at = datetime.utcnow()
            db.session.commit()
            
            # Get recipients
            recipients = Recipient.query.filter_by(
                recipient_list_id=campaign.recipient_list_id
            ).all()
            
            if not recipients:
                campaign.status = 'failed'
                campaign.completed_at = datetime.utcnow()
                db.session.commit()
                return {'success': False, 'error': 'No recipients found'}
            
            # Start sending in background thread
            thread = threading.Thread(
                target=self._send_campaign_background,
                args=(campaign.id, recipients)
            )
            thread.daemon = True
            thread.start()
            
            return {
                'success': True,
                'total_recipients': len(recipients)
            }
            
        except Exception as e:
            logger.error(f"Failed to start campaign: {str(e)}")
            campaign.status = 'failed'
            campaign.completed_at = datetime.utcnow()
            db.session.commit()
            return {'success': False, 'error': str(e)}
    
    def _send_campaign_background(self, campaign_id, recipients):
        """Send campaign in background thread"""
        try:
            # Get fresh campaign instance
            campaign = BulkCampaign.query.get(campaign_id)
            if not campaign:
                return
            
            sent_count = 0
            failed_count = 0
            
            # Prepare recipient data
            recipient_data = []
            for recipient in recipients:
                recipient_data.append({
                    'id': recipient.id,
                    'email': recipient.email,
                    'name': recipient.name or '',
                    'custom_fields': recipient.custom_fields or {}
                })
            
            # Send bulk emails
            result = self.smtp_service.send_bulk_emails(
                campaign.smtp_account,
                recipient_data,
                campaign.subject,
                campaign.body,
                campaign.html_body
            )
            
            # Process results
            for email_result in result['results']:
                recipient = next(
                    (r for r in recipients if r.email == email_result['email']),
                    None
                )
                
                if recipient:
                    # Create campaign recipient record
                    campaign_recipient = CampaignRecipient(
                        campaign_id=campaign.id,
                        recipient_id=recipient.id,
                        status=email_result['status'],
                        sent_at=datetime.utcnow() if email_result['status'] == 'sent' else None,
                        error_message=email_result.get('message') if email_result['status'] == 'failed' else None
                    )
                    db.session.add(campaign_recipient)
                    
                    # Create log entry
                    log_entry = CampaignLog(
                        campaign_id=campaign.id,
                        recipient_email=recipient.email,
                        status=email_result['status'],
                        message=email_result['message'],
                        timestamp=datetime.utcnow()
                    )
                    db.session.add(log_entry)
                    
                    if email_result['status'] == 'sent':
                        sent_count += 1
                    else:
                        failed_count += 1
            
            # Update campaign
            campaign.sent_count = sent_count
            campaign.failed_count = failed_count
            campaign.status = 'completed'
            campaign.completed_at = datetime.utcnow()
            
            db.session.commit()
            
            logger.info(f"Campaign {campaign_id} completed: {sent_count} sent, {failed_count} failed")
            
        except Exception as e:
            logger.error(f"Campaign {campaign_id} failed: {str(e)}")
            
            # Update campaign status to failed
            try:
                campaign = BulkCampaign.query.get(campaign_id)
                if campaign:
                    campaign.status = 'failed'
                    campaign.completed_at = datetime.utcnow()
                    db.session.commit()
            except:
                pass
    
    def get_campaign_stats(self, campaign_id):
        """Get campaign statistics"""
        try:
            campaign = BulkCampaign.query.get(campaign_id)
            if not campaign:
                return None
            
            # Get detailed stats
            total_recipients = CampaignRecipient.query.filter_by(campaign_id=campaign_id).count()
            sent_count = CampaignRecipient.query.filter_by(campaign_id=campaign_id, status='sent').count()
            failed_count = CampaignRecipient.query.filter_by(campaign_id=campaign_id, status='failed').count()
            pending_count = total_recipients - sent_count - failed_count
            
            return {
                'campaign_id': campaign_id,
                'status': campaign.status,
                'total_recipients': total_recipients,
                'sent_count': sent_count,
                'failed_count': failed_count,
                'pending_count': pending_count,
                'success_rate': (sent_count / total_recipients * 100) if total_recipients > 0 else 0,
                'started_at': campaign.started_at.isoformat() if campaign.started_at else None,
                'completed_at': campaign.completed_at.isoformat() if campaign.completed_at else None
            }
            
        except Exception as e:
            logger.error(f"Failed to get campaign stats: {str(e)}")
            return None
    
    def get_campaign_logs(self, campaign_id, page=1, per_page=50):
        """Get campaign logs with pagination"""
        try:
            logs = CampaignLog.query.filter_by(campaign_id=campaign_id)\
                .order_by(CampaignLog.timestamp.desc())\
                .paginate(page=page, per_page=per_page, error_out=False)
            
            return {
                'logs': [{
                    'id': log.id,
                    'recipient_email': log.recipient_email,
                    'status': log.status,
                    'message': log.message,
                    'timestamp': log.timestamp.isoformat()
                } for log in logs.items],
                'pagination': {
                    'page': logs.page,
                    'pages': logs.pages,
                    'per_page': logs.per_page,
                    'total': logs.total,
                    'has_next': logs.has_next,
                    'has_prev': logs.has_prev
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to get campaign logs: {str(e)}")
            return None
    
    def pause_campaign(self, campaign_id):
        """Pause a running campaign"""
        try:
            campaign = BulkCampaign.query.get(campaign_id)
            if not campaign:
                return False, "Campaign not found"
            
            if campaign.status != 'sending':
                return False, "Campaign is not currently sending"
            
            campaign.status = 'paused'
            db.session.commit()
            
            return True, "Campaign paused successfully"
            
        except Exception as e:
            logger.error(f"Failed to pause campaign: {str(e)}")
            return False, str(e)
    
    def resume_campaign(self, campaign_id):
        """Resume a paused campaign"""
        try:
            campaign = BulkCampaign.query.get(campaign_id)
            if not campaign:
                return False, "Campaign not found"
            
            if campaign.status != 'paused':
                return False, "Campaign is not paused"
            
            # Get remaining recipients
            sent_recipients = CampaignRecipient.query.filter_by(
                campaign_id=campaign_id
            ).with_entities(CampaignRecipient.recipient_id).all()
            
            sent_ids = [r.recipient_id for r in sent_recipients]
            
            remaining_recipients = Recipient.query.filter(
                Recipient.recipient_list_id == campaign.recipient_list_id,
                ~Recipient.id.in_(sent_ids)
            ).all()
            
            if not remaining_recipients:
                campaign.status = 'completed'
                campaign.completed_at = datetime.utcnow()
                db.session.commit()
                return True, "Campaign completed - no remaining recipients"
            
            # Resume sending
            campaign.status = 'sending'
            db.session.commit()
            
            # Start background thread for remaining recipients
            thread = threading.Thread(
                target=self._send_campaign_background,
                args=(campaign_id, remaining_recipients)
            )
            thread.daemon = True
            thread.start()
            
            return True, f"Campaign resumed with {len(remaining_recipients)} remaining recipients"
            
        except Exception as e:
            logger.error(f"Failed to resume campaign: {str(e)}")
            return False, str(e)
