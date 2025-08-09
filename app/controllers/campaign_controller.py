"""
Campaign Controller
Handles email campaign management and execution
"""

from flask import request, jsonify
from flask_login import login_required, current_user
from app.models import BulkCampaign, RecipientList, SMTPAccount, EmailTemplate, CampaignRecipient, CampaignLog
from app.database import db
from app.services.smtp_service import SMTPService
from app.services.campaign_service import CampaignService
from datetime import datetime
import json

class CampaignController:
    """Campaign controller for email campaign management"""
    
    @staticmethod
    @login_required
    def get_campaigns():
        """Get all campaigns for current user"""
        try:
            page = request.args.get('page', 1, type=int)
            per_page = request.args.get('per_page', 10, type=int)
            status = request.args.get('status')
            
            query = BulkCampaign.query.filter_by(user_id=current_user.id)
            
            if status:
                query = query.filter_by(status=status)
            
            campaigns = query.order_by(BulkCampaign.created_at.desc()).paginate(
                page=page, per_page=per_page, error_out=False
            )
            
            return jsonify({
                'campaigns': [{
                    'id': campaign.id,
                    'name': campaign.name,
                    'subject': campaign.subject,
                    'status': campaign.status,
                    'total_recipients': campaign.total_recipients,
                    'sent_count': campaign.sent_count,
                    'failed_count': campaign.failed_count,
                    'created_at': campaign.created_at.isoformat(),
                    'scheduled_at': campaign.scheduled_at.isoformat() if campaign.scheduled_at else None,
                    'completed_at': campaign.completed_at.isoformat() if campaign.completed_at else None,
                    'smtp_account_id': campaign.smtp_account_id,
                    'recipient_list_id': campaign.recipient_list_id
                } for campaign in campaigns.items],
                'pagination': {
                    'page': campaigns.page,
                    'pages': campaigns.pages,
                    'per_page': campaigns.per_page,
                    'total': campaigns.total,
                    'has_next': campaigns.has_next,
                    'has_prev': campaigns.has_prev
                }
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get campaigns: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def create_campaign():
        """Create new email campaign"""
        try:
            data = request.get_json()
            
            # Validate required fields
            required_fields = ['name', 'subject', 'body', 'smtp_account_id', 'recipient_list_id']
            if not data or not all(k in data for k in required_fields):
                return jsonify({'error': 'Missing required fields'}), 400
            
            # Validate SMTP account belongs to user
            smtp_account = SMTPAccount.query.filter_by(
                id=data['smtp_account_id'],
                user_id=current_user.id
            ).first()
            
            if not smtp_account:
                return jsonify({'error': 'SMTP account not found'}), 404
            
            # Validate recipient list belongs to user
            recipient_list = RecipientList.query.filter_by(
                id=data['recipient_list_id'],
                user_id=current_user.id
            ).first()
            
            if not recipient_list:
                return jsonify({'error': 'Recipient list not found'}), 404
            
            # Create campaign
            campaign = BulkCampaign(
                user_id=current_user.id,
                name=data['name'],
                subject=data['subject'],
                body=data['body'],
                html_body=data.get('html_body'),
                smtp_account_id=data['smtp_account_id'],
                recipient_list_id=data['recipient_list_id'],
                status='draft',
                total_recipients=recipient_list.recipient_count,
                scheduled_at=datetime.fromisoformat(data['scheduled_at']) if data.get('scheduled_at') else None
            )
            
            db.session.add(campaign)
            db.session.commit()
            
            return jsonify({
                'message': 'Campaign created successfully',
                'campaign': {
                    'id': campaign.id,
                    'name': campaign.name,
                    'subject': campaign.subject,
                    'status': campaign.status,
                    'total_recipients': campaign.total_recipients,
                    'created_at': campaign.created_at.isoformat()
                }
            }), 201
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to create campaign: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def get_campaign(campaign_id):
        """Get specific campaign details"""
        try:
            campaign = BulkCampaign.query.filter_by(
                id=campaign_id,
                user_id=current_user.id
            ).first()
            
            if not campaign:
                return jsonify({'error': 'Campaign not found'}), 404
            
            return jsonify({
                'campaign': {
                    'id': campaign.id,
                    'name': campaign.name,
                    'subject': campaign.subject,
                    'body': campaign.body,
                    'html_body': campaign.html_body,
                    'status': campaign.status,
                    'total_recipients': campaign.total_recipients,
                    'sent_count': campaign.sent_count,
                    'failed_count': campaign.failed_count,
                    'created_at': campaign.created_at.isoformat(),
                    'scheduled_at': campaign.scheduled_at.isoformat() if campaign.scheduled_at else None,
                    'completed_at': campaign.completed_at.isoformat() if campaign.completed_at else None,
                    'smtp_account_id': campaign.smtp_account_id,
                    'recipient_list_id': campaign.recipient_list_id,
                    'smtp_account': {
                        'id': campaign.smtp_account.id,
                        'name': campaign.smtp_account.name,
                        'email': campaign.smtp_account.email
                    } if campaign.smtp_account else None,
                    'recipient_list': {
                        'id': campaign.recipient_list.id,
                        'name': campaign.recipient_list.name,
                        'recipient_count': campaign.recipient_list.recipient_count
                    } if campaign.recipient_list else None
                }
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get campaign: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def update_campaign(campaign_id):
        """Update campaign"""
        try:
            campaign = BulkCampaign.query.filter_by(
                id=campaign_id,
                user_id=current_user.id
            ).first()
            
            if not campaign:
                return jsonify({'error': 'Campaign not found'}), 404
            
            if campaign.status in ['sending', 'completed']:
                return jsonify({'error': 'Cannot update campaign that is sending or completed'}), 400
            
            data = request.get_json()
            if not data:
                return jsonify({'error': 'No data provided'}), 400
            
            # Update fields
            if 'name' in data:
                campaign.name = data['name']
            if 'subject' in data:
                campaign.subject = data['subject']
            if 'body' in data:
                campaign.body = data['body']
            if 'html_body' in data:
                campaign.html_body = data['html_body']
            if 'scheduled_at' in data:
                campaign.scheduled_at = datetime.fromisoformat(data['scheduled_at']) if data['scheduled_at'] else None
            
            db.session.commit()
            
            return jsonify({
                'message': 'Campaign updated successfully',
                'campaign': {
                    'id': campaign.id,
                    'name': campaign.name,
                    'subject': campaign.subject,
                    'status': campaign.status
                }
            }), 200
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to update campaign: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def delete_campaign(campaign_id):
        """Delete campaign"""
        try:
            campaign = BulkCampaign.query.filter_by(
                id=campaign_id,
                user_id=current_user.id
            ).first()
            
            if not campaign:
                return jsonify({'error': 'Campaign not found'}), 404
            
            if campaign.status == 'sending':
                return jsonify({'error': 'Cannot delete campaign that is currently sending'}), 400
            
            db.session.delete(campaign)
            db.session.commit()
            
            return jsonify({'message': 'Campaign deleted successfully'}), 200
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to delete campaign: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def send_campaign(campaign_id):
        """Send campaign immediately"""
        try:
            campaign = BulkCampaign.query.filter_by(
                id=campaign_id,
                user_id=current_user.id
            ).first()
            
            if not campaign:
                return jsonify({'error': 'Campaign not found'}), 404
            
            if campaign.status != 'draft':
                return jsonify({'error': 'Campaign must be in draft status to send'}), 400
            
            # Use campaign service to send
            campaign_service = CampaignService()
            result = campaign_service.send_campaign(campaign)
            
            if result['success']:
                return jsonify({
                    'message': 'Campaign sending started',
                    'campaign_id': campaign.id,
                    'total_recipients': result['total_recipients']
                }), 200
            else:
                return jsonify({'error': result['error']}), 400
                
        except Exception as e:
            return jsonify({'error': f'Failed to send campaign: {str(e)}'}), 500
