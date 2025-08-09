"""
Enhanced Campaigns API Routes with JWT Authentication
Handles comprehensive email campaign management with full CRUD operations
"""

from flask import Blueprint, request, jsonify, current_app
from app.models import BulkCampaign, SMTPAccount, RecipientList, EmailTemplate
from app.database import db
from app.utils.jwt_utils import jwt_required, get_current_user
from sqlalchemy import desc, and_, or_
from datetime import datetime, timezone
import json
import logging

logger = logging.getLogger(__name__)
campaigns_jwt_bp = Blueprint('campaigns_jwt', __name__)

@campaigns_jwt_bp.route('', methods=['GET'])
@jwt_required
def get_campaigns():
    """Get all campaigns for current user with advanced filtering and search"""
    try:
        # Get current user from JWT
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401
        
        # Pagination parameters
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 10, type=int), 100)  # Max 100 per page
        
        # Filter parameters
        status = request.args.get('status')
        campaign_type = request.args.get('campaign_type')
        search = request.args.get('search', '').strip()
        sort_by = request.args.get('sort_by', 'created_at')
        sort_order = request.args.get('sort_order', 'desc')
        
        # Build query
        query = BulkCampaign.query.filter_by(user_id=current_user.id)
        
        # Apply filters
        if status:
            if ',' in status:
                statuses = status.split(',')
                query = query.filter(BulkCampaign.status.in_(statuses))
            else:
                query = query.filter_by(status=status)
        
        if campaign_type:
            query = query.filter_by(campaign_type=campaign_type)
        
        # Search functionality
        if search:
            search_filter = or_(
                BulkCampaign.name.ilike(f'%{search}%'),
                BulkCampaign.subject.ilike(f'%{search}%'),
                BulkCampaign.from_email.ilike(f'%{search}%')
            )
            query = query.filter(search_filter)
        
        # Sorting
        if sort_by in ['created_at', 'updated_at', 'name', 'status', 'sent_count']:
            sort_column = getattr(BulkCampaign, sort_by)
            if sort_order.lower() == 'asc':
                query = query.order_by(sort_column.asc())
            else:
                query = query.order_by(sort_column.desc())
        else:
            query = query.order_by(desc(BulkCampaign.created_at))
        
        # Execute pagination
        campaigns = query.paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        # Build response data
        result = []
        for campaign in campaigns.items:
            campaign_data = campaign.to_dict()
            campaign_data['analytics'] = campaign.get_analytics_summary()
            result.append(campaign_data)
        
        # Get summary statistics
        total_campaigns = BulkCampaign.query.filter_by(user_id=current_user.id).count()
        active_campaigns = BulkCampaign.query.filter_by(
            user_id=current_user.id, 
            status='sending'
        ).count()
        
        return jsonify({
            'success': True,
            'data': result,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': campaigns.total,
                'pages': campaigns.pages
            },
            'summary': {
                'total_campaigns': total_campaigns,
                'active_campaigns': active_campaigns,
                'filtered_count': campaigns.total
            }
        })
        
    except Exception as e:
        logger.error(f"Error fetching campaigns: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to fetch campaigns'
        }), 500

@campaigns_jwt_bp.route('', methods=['POST'])
@jwt_required
def create_campaign():
    """Create a new email campaign with comprehensive validation"""
    try:
        # Get current user from JWT
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401
            
        data = request.get_json()
        
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        # Validate required fields (using actual DB field names)
        # For two-step workflow, subject and content can be empty initially
        required_fields = ['name', 'from_email', 'from_name', 'recipient_list_id']
        for field in required_fields:
            if field not in data or not str(data[field]).strip():
                return jsonify({'success': False, 'error': f'{field} is required'}), 400

        # Subject and content are optional for draft campaigns (two-step workflow)
        if 'subject' not in data:
            data['subject'] = ''
        if 'content' not in data:
            data['content'] = ''

        # Validate recipient list exists and belongs to user
        from app.models.recipient import RecipientList  # Import from app.models.recipient to use correct table name
        recipient_list = RecipientList.query.filter_by(
            id=data['recipient_list_id'],
            user_id=current_user.id
        ).first()

        if not recipient_list:
            return jsonify({'success': False, 'error': 'Recipient list not found'}), 404

        # Create new campaign (using actual DB field names)
        new_campaign = BulkCampaign(
            user_id=current_user.id,
            name=data['name'].strip(),
            subject=data['subject'].strip(),
            content=data['content'],
            from_email=data['from_email'].strip(),
            from_name=data['from_name'].strip(),
            reply_to=data.get('reply_to', '').strip() or None,
            smtp_account_id=data.get('smtp_account_id'),
            recipient_list_id=data.get('recipient_list_id'),
            recipient_count=recipient_list.total_recipients or 0,  # Set recipient count from list
            status='draft'
        )
        
        db.session.add(new_campaign)
        db.session.commit()
        
        logger.info(f"Campaign created: {new_campaign.id} by user {current_user.id}")
        
        return jsonify({
            'success': True,
            'data': new_campaign.to_dict(),
            'message': 'Campaign created successfully'
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error creating campaign: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to create campaign'
        }), 500

@campaigns_jwt_bp.route('/<int:campaign_id>', methods=['GET'])
@jwt_required
def get_campaign(campaign_id):
    """Get a specific campaign with full details"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401
            
        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()
        
        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404
        
        # Get full campaign data
        campaign_data = campaign.to_dict()
        campaign_data['analytics'] = campaign.get_analytics_summary()
        
        return jsonify({
            'success': True,
            'data': campaign_data
        })

    except Exception as e:
        logger.error(f"Error fetching campaign {campaign_id}: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to fetch campaign'
        }), 500

@campaigns_jwt_bp.route('/<int:campaign_id>', methods=['PUT'])
@jwt_required
def update_campaign(campaign_id):
    """Update a campaign"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401

        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()

        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404

        # Check if campaign can be edited
        if campaign.status not in ['draft', 'scheduled', 'paused']:
            return jsonify({
                'success': False,
                'error': f'Cannot edit campaign with status: {campaign.status}'
            }), 400

        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400

        # Update allowed fields
        updatable_fields = [
            'name', 'subject', 'content', 'from_name', 'from_email', 'reply_to',
            'smtp_account_id', 'scheduled_at'
        ]

        for field in updatable_fields:
            if field in data:
                if field == 'scheduled_at' and data[field]:
                    try:
                        from datetime import datetime
                        setattr(campaign, field, datetime.fromisoformat(data[field].replace('Z', '+00:00')))
                    except ValueError:
                        return jsonify({'success': False, 'error': 'Invalid scheduled time format'}), 400
                else:
                    setattr(campaign, field, data[field])

        from datetime import datetime
        campaign.updated_at = datetime.utcnow()
        db.session.commit()

        logger.info(f"Campaign updated: {campaign.id} by user {current_user.id}")

        return jsonify({
            'success': True,
            'data': campaign.to_dict(),
            'message': 'Campaign updated successfully'
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error updating campaign {campaign_id}: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to update campaign'
        }), 500

@campaigns_jwt_bp.route('/<int:campaign_id>', methods=['DELETE'])
@jwt_required
def delete_campaign(campaign_id):
    """Delete a campaign"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401
            
        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()
        
        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404
        
        campaign_name = campaign.name
        db.session.delete(campaign)
        db.session.commit()
        
        logger.info(f"Campaign deleted: {campaign_id} ({campaign_name}) by user {current_user.id}")
        
        return jsonify({
            'success': True,
            'message': 'Campaign deleted successfully'
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error deleting campaign {campaign_id}: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to delete campaign'
        }), 500

@campaigns_jwt_bp.route('/<int:campaign_id>/duplicate', methods=['POST'])
@jwt_required
def duplicate_campaign(campaign_id):
    """Duplicate a campaign"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401

        original_campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()

        if not original_campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404

        data = request.get_json() or {}
        new_name = data.get('name', f"{original_campaign.name} (Copy)")

        # Create duplicate campaign
        duplicate_campaign = BulkCampaign(
            user_id=current_user.id,
            name=new_name,
            subject=original_campaign.subject,
            content=original_campaign.content,
            from_name=original_campaign.from_name,
            from_email=original_campaign.from_email,
            reply_to=original_campaign.reply_to,
            smtp_account_id=original_campaign.smtp_account_id,
            status='draft'  # Always start as draft
        )

        db.session.add(duplicate_campaign)
        db.session.commit()

        logger.info(f"Campaign duplicated: {original_campaign.id} -> {duplicate_campaign.id} by user {current_user.id}")

        return jsonify({
            'success': True,
            'data': duplicate_campaign.to_dict(),
            'message': 'Campaign duplicated successfully'
        }), 201

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error duplicating campaign {campaign_id}: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to duplicate campaign'
        }), 500

@campaigns_jwt_bp.route('/<int:campaign_id>/send', methods=['POST'])
@jwt_required
def send_campaign(campaign_id):
    """Send a campaign"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401

        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()

        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404

        if campaign.status not in ['draft', 'scheduled']:
            return jsonify({
                'success': False,
                'error': f'Cannot send campaign with status: {campaign.status}'
            }), 400

        # Update campaign status
        campaign.status = 'sending'
        campaign.started_at = datetime.now(timezone.utc)
        db.session.commit()

        # Use subprocess to call our working campaign sender
        import subprocess
        import os

        try:
            # Get the backend directory path
            backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            script_path = os.path.join(backend_dir, 'campaign_sender.py')

            # Run the campaign sender script in background
            subprocess.Popen([
                'python', script_path
            ], cwd=backend_dir)

            logger.info(f"Campaign sender script triggered for campaign {campaign.id}")

        except Exception as e:
            logger.error(f"Error triggering campaign sender: {e}")
            campaign.status = 'failed'
            db.session.commit()

        logger.info(f"Campaign send initiated: {campaign.id} by user {current_user.id}")

        return jsonify({
            'success': True,
            'message': 'Campaign sending initiated',
            'data': campaign.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error sending campaign {campaign_id}: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to send campaign'
        }), 500

@campaigns_jwt_bp.route('/<int:campaign_id>/pause', methods=['POST'])
@jwt_required
def pause_campaign(campaign_id):
    """Pause a sending campaign"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401

        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()

        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404

        if campaign.status != 'sending':
            return jsonify({
                'success': False,
                'error': f'Cannot pause campaign with status: {campaign.status}'
            }), 400

        campaign.status = 'paused'
        db.session.commit()

        logger.info(f"Campaign paused: {campaign.id} by user {current_user.id}")

        return jsonify({
            'success': True,
            'message': 'Campaign paused successfully',
            'data': campaign.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error pausing campaign {campaign_id}: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to pause campaign'
        }), 500

@campaigns_jwt_bp.route('/<int:campaign_id>/resume', methods=['POST'])
@jwt_required
def resume_campaign(campaign_id):
    """Resume a paused campaign"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401

        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()

        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404

        if campaign.status != 'paused':
            return jsonify({
                'success': False,
                'error': f'Cannot resume campaign with status: {campaign.status}'
            }), 400

        campaign.status = 'sending'
        db.session.commit()

        logger.info(f"Campaign resumed: {campaign.id} by user {current_user.id}")

        return jsonify({
            'success': True,
            'message': 'Campaign resumed successfully',
            'data': campaign.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error resuming campaign {campaign_id}: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to resume campaign'
        }), 500

@campaigns_jwt_bp.route('/<int:campaign_id>/cancel', methods=['POST'])
@jwt_required
def cancel_campaign(campaign_id):
    """Cancel a campaign"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401

        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()

        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404

        if campaign.status in ['sent', 'cancelled']:
            return jsonify({
                'success': False,
                'error': f'Cannot cancel campaign with status: {campaign.status}'
            }), 400

        campaign.status = 'cancelled'
        db.session.commit()

        logger.info(f"Campaign cancelled: {campaign.id} by user {current_user.id}")

        return jsonify({
            'success': True,
            'message': 'Campaign cancelled successfully',
            'data': campaign.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error cancelling campaign {campaign_id}: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to cancel campaign'
        }), 500
