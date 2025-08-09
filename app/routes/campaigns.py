"""
Enhanced Campaigns API Routes
Handles comprehensive email campaign management with full CRUD operations
"""

from flask import Blueprint, request, jsonify
from app.models import BulkCampaign, SMTPAccount, RecipientList, EmailTemplate
from app.database import db
from app.utils.jwt_utils import jwt_required, get_current_user
from sqlalchemy import desc, and_, or_
from datetime import datetime, timezone
import json
import logging

logger = logging.getLogger(__name__)
campaigns_bp = Blueprint('campaigns', __name__)

@campaigns_bp.route('', methods=['GET'])
@jwt_required
def get_campaigns():
    """Get all campaigns for current user with advanced filtering and search"""
    try:
        # Pagination parameters
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 10, type=int), 100)  # Max 100 per page

        # Filter parameters
        status = request.args.get('status')
        search = request.args.get('search', '').strip()
        sort_by = request.args.get('sort_by', 'created_at')
        sort_order = request.args.get('sort_order', 'desc')

        # Date range filters
        date_from = request.args.get('date_from')
        date_to = request.args.get('date_to')

        # Get current user from JWT
        current_user = get_current_user()

        # Build query
        query = BulkCampaign.query.filter_by(user_id=current_user.id)

        # Apply filters
        if status:
            if ',' in status:
                statuses = status.split(',')
                query = query.filter(BulkCampaign.status.in_(statuses))
            else:
                query = query.filter_by(status=status)

        # Search functionality
        if search:
            search_filter = or_(
                BulkCampaign.name.ilike(f'%{search}%'),
                BulkCampaign.subject.ilike(f'%{search}%'),
                BulkCampaign.from_email.ilike(f'%{search}%')
            )
            query = query.filter(search_filter)

        # Date range filtering
        if date_from:
            try:
                date_from_obj = datetime.fromisoformat(date_from.replace('Z', '+00:00'))
                query = query.filter(BulkCampaign.created_at >= date_from_obj)
            except ValueError:
                pass

        if date_to:
            try:
                date_to_obj = datetime.fromisoformat(date_to.replace('Z', '+00:00'))
                query = query.filter(BulkCampaign.created_at <= date_to_obj)
            except ValueError:
                pass

        # Sorting
        if sort_by in ['created_at', 'updated_at', 'name', 'status', 'sent_count', 'open_count']:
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
            # Add analytics summary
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
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        return jsonify({
            'success': False,
            'error': 'Failed to fetch campaigns'
        }), 500

@campaigns_bp.route('', methods=['POST'])
@jwt_required
def create_campaign():
    """Create a new email campaign with comprehensive validation and spam checking"""
    try:
        # Get current user from JWT
        current_user = get_current_user()
        data = request.get_json()

        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400

        # Required fields based on current model
        required_fields = ['name', 'subject', 'content', 'from_email', 'smtp_account_id', 'recipient_list_id']
        for field in required_fields:
            if field not in data or not str(data[field]).strip():
                return jsonify({'success': False, 'error': f'{field} is required'}), 400

        # Validate SMTP account
        smtp_account = SMTPAccount.query.filter_by(
            id=data['smtp_account_id'],
            user_id=current_user.id
        ).first()
        if not smtp_account:
            return jsonify({'success': False, 'error': 'Invalid SMTP account'}), 400

        # Validate recipient list
        recipient_list = RecipientList.query.filter_by(
            id=data['recipient_list_id'],
            user_id=current_user.id
        ).first()
        if not recipient_list:
            return jsonify({'success': False, 'error': 'Invalid recipient list'}), 400

        # Parse scheduled time if provided
        scheduled_at = None
        if data.get('scheduled_at'):
            try:
                scheduled_at = datetime.fromisoformat(data['scheduled_at'].replace('Z', '+00:00'))
            except ValueError:
                return jsonify({'success': False, 'error': 'Invalid scheduled time format'}), 400

        # Create new campaign with enhanced features
        new_campaign = BulkCampaign(
            user_id=current_user.id,
            name=data['name'].strip(),
            subject=data['subject'].strip(),
            content=data['content'],
            from_name=data.get('from_name', '').strip(),
            from_email=data['from_email'].strip(),
            reply_to=data.get('reply_to', '').strip(),
            smtp_account_id=data['smtp_account_id'],
            recipient_list_id=data['recipient_list_id'],
            status=data.get('status', 'draft'),
            scheduled_at=scheduled_at,
            # Enhanced features
            track_opens=data.get('track_opens', True),
            track_clicks=data.get('track_clicks', True),
            unsubscribe_link=data.get('unsubscribe_link', True),
            custom_unsubscribe_url=data.get('custom_unsubscribe_url'),
            template_id=data.get('template_id'),
            personalization_fields=json.dumps(data.get('personalization_fields', [])) if data.get('personalization_fields') else None,
            ab_test_enabled=data.get('ab_test_enabled', False),
            ab_test_type=data.get('ab_test_type'),
            ab_test_variants=json.dumps(data.get('ab_test_variants', [])) if data.get('ab_test_variants') else None,
            send_rate_limit=data.get('send_rate_limit', 0),
            timezone=data.get('timezone', 'UTC'),
            priority=data.get('priority', 'normal')
        )

        # Perform spam check
        from app.utils.spam_checker import spam_checker
        spam_result = spam_checker.check_spam(
            subject=new_campaign.subject,
            content=new_campaign.content,
            from_email=new_campaign.from_email,
            from_name=new_campaign.from_name
        )
        
        # Set spam check results
        new_campaign.set_spam_check_result(
            score=spam_result['spam_score'],
            issues=spam_result['issues']
        )

        db.session.add(new_campaign)
        db.session.commit()

        logger.info(f"Campaign created: {new_campaign.id} by user {current_user.id}")

        # Return campaign data with spam check results
        campaign_data = new_campaign.to_dict()
        campaign_data['spam_check'] = spam_result

        return jsonify({
            'success': True,
            'data': campaign_data,
            'message': 'Campaign created successfully'
        }), 201

    except Exception as e:
        db.session.rollback()
        logger.error(f"Error creating campaign: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to create campaign'
        }), 500

@campaigns_bp.route('/<int:campaign_id>', methods=['GET'])
@jwt_required
def get_campaign(campaign_id):
    """Get a specific campaign with full details"""
    try:
        current_user = get_current_user()
        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()

        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404

        # Get full campaign data
        campaign_data = campaign.to_dict()
        campaign_data['analytics'] = campaign.get_analytics_summary()

        # Add related data
        if campaign.smtp_account_id:
            smtp_account = SMTPAccount.query.get(campaign.smtp_account_id)
            if smtp_account:
                campaign_data['smtp_account'] = {
                    'id': smtp_account.id,
                    'name': smtp_account.name,
                    'email': smtp_account.email
                }

        if campaign.recipient_list_id:
            recipient_list = RecipientList.query.get(campaign.recipient_list_id)
            if recipient_list:
                campaign_data['recipient_list'] = {
                    'id': recipient_list.id,
                    'name': recipient_list.name,
                    'total_recipients': recipient_list.total_recipients
                }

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

@campaigns_bp.route('/<int:campaign_id>', methods=['PUT'])
@jwt_required
def update_campaign(campaign_id):
    """Update a campaign"""
    try:
        current_user = get_current_user()
        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()

        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404

        # Check if campaign can be edited
        if not campaign.can_edit():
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
            'smtp_account_id', 'recipient_list_id', 'template_id',
            'priority', 'scheduled_at', 'timezone', 'track_opens', 'track_clicks',
            'unsubscribe_link', 'custom_unsubscribe_url', 'spam_score',
            'spam_checked', 'spam_issues', 'attachments', 'personalization_fields',
            'ab_test_enabled', 'ab_test_type', 'ab_test_variants', 'ab_test_winner',
            'send_rate_limit'
        ]

        for field in updatable_fields:
            if field in data:
                if field == 'scheduled_at' and data[field]:
                    try:
                        setattr(campaign, field, datetime.fromisoformat(data[field].replace('Z', '+00:00')))
                    except ValueError:
                        return jsonify({'success': False, 'error': 'Invalid scheduled time format'}), 400
                elif field == 'tags':
                    setattr(campaign, field, json.dumps(data[field]) if data[field] else None)
                else:
                    setattr(campaign, field, data[field])

        campaign.updated_at = datetime.now(timezone.utc)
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

@campaigns_bp.route('/<int:campaign_id>', methods=['DELETE'])
@jwt_required
def delete_campaign(campaign_id):
    """Delete a campaign"""
    try:
        current_user = get_current_user()
        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()

        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404

        # Check if campaign can be deleted
        if not campaign.can_delete():
            return jsonify({
                'success': False,
                'error': f'Cannot delete campaign with status: {campaign.status}'
            }), 400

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

@campaigns_bp.route('/<int:campaign_id>/duplicate', methods=['POST'])
@jwt_required
def duplicate_campaign(campaign_id):
    """Duplicate a campaign"""
    try:
        current_user = get_current_user()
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
            recipient_list_id=original_campaign.recipient_list_id,
            template_id=original_campaign.template_id,
            campaign_type=original_campaign.campaign_type,
            priority=original_campaign.priority,
            scheduled_at=original_campaign.scheduled_at,
            track_opens=original_campaign.track_opens,
            track_clicks=original_campaign.track_clicks,
            unsubscribe_link=original_campaign.unsubscribe_link,
            custom_unsubscribe_url=original_campaign.custom_unsubscribe_url,
            spam_score=original_campaign.spam_score,
            spam_checked=original_campaign.spam_checked,
            spam_issues=original_campaign.spam_issues,
            attachments=original_campaign.attachments,
            personalization_fields=original_campaign.personalization_fields,
            ab_test_enabled=original_campaign.ab_test_enabled,
            ab_test_type=original_campaign.ab_test_type,
            ab_test_variants=original_campaign.ab_test_variants,
            ab_test_winner=original_campaign.ab_test_winner,
            send_rate_limit=original_campaign.send_rate_limit,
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

@campaigns_bp.route('/<int:campaign_id>/send', methods=['POST'])
@jwt_required
def send_campaign(campaign_id):
    """Send a campaign"""
    try:
        current_user = get_current_user()
        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()

        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404

        if not campaign.can_send():
            return jsonify({
                'success': False,
                'error': f'Cannot send campaign with status: {campaign.status}'
            }), 400

        # Update campaign status
        campaign.status = 'sending'
        campaign.started_at = datetime.now(timezone.utc)
        db.session.commit()

        # TODO: Implement actual email sending logic here
        # This would typically involve a background task queue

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

@campaigns_bp.route('/<int:campaign_id>/pause', methods=['POST'])
@jwt_required
def pause_campaign(campaign_id):
    """Pause a sending campaign"""
    try:
        current_user = get_current_user()
        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()

        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404

        if not campaign.can_pause():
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

@campaigns_bp.route('/<int:campaign_id>/resume', methods=['POST'])
@jwt_required
def resume_campaign(campaign_id):
    """Resume a paused campaign"""
    try:
        current_user = get_current_user()
        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()

        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404

        if not campaign.can_resume():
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

@campaigns_bp.route('/<int:campaign_id>/spam-check', methods=['POST'])
@jwt_required
def check_campaign_spam(campaign_id):
    """Check campaign for spam indicators"""
    try:
        current_user = get_current_user()
        
        # Get campaign
        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()
        
        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404
        
        # Perform spam check
        from app.utils.spam_checker import spam_checker
        spam_result = spam_checker.check_spam(
            subject=campaign.subject,
            content=campaign.content,
            from_email=campaign.from_email,
            from_name=campaign.from_name
        )
        
        # Update campaign with spam check results
        campaign.set_spam_check_result(
            score=spam_result['spam_score'],
            issues=spam_result['issues']
        )
        db.session.commit()
        
        # Get recommendations
        recommendations = spam_checker.get_recommendations(spam_result['issues'])
        
        return jsonify({
            'success': True,
            'data': {
                'campaign_id': campaign_id,
                'spam_check': spam_result,
                'recommendations': recommendations
            },
            'message': 'Spam check completed'
        }), 200
        
    except Exception as e:
        logger.error(f"Error checking campaign spam: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@campaigns_bp.route('/<int:campaign_id>/attachments', methods=['POST'])
@jwt_required
def add_campaign_attachment(campaign_id):
    """Add attachment to campaign"""
    try:
        current_user = get_current_user()
        
        # Get campaign
        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()
        
        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404
        
        # Check if campaign is editable
        if campaign.status not in ['draft']:
            return jsonify({'success': False, 'error': 'Cannot add attachments to sent campaign'}), 400
        
        # Check if file was uploaded
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'error': 'No file selected'}), 400
        
        # Save file
        from app.utils.file_upload import file_upload_manager
        try:
            attachment_metadata = file_upload_manager.save_file(file, campaign_id=campaign_id)
            
            # Add attachment to campaign
            attachment = campaign.add_attachment(
                filename=attachment_metadata['original_filename'],
                file_path=attachment_metadata['file_path'],
                file_size=attachment_metadata['file_size'],
                mime_type=attachment_metadata['mime_type']
            )
            
            db.session.commit()
            
            return jsonify({
                'success': True,
                'data': attachment,
                'message': 'Attachment added successfully'
            }), 201
            
        except ValueError as e:
            return jsonify({'success': False, 'error': str(e)}), 400
        
    except Exception as e:
        logger.error(f"Error adding campaign attachment: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@campaigns_bp.route('/<int:campaign_id>/attachments/<filename>', methods=['DELETE'])
@jwt_required
def remove_campaign_attachment(campaign_id, filename):
    """Remove attachment from campaign"""
    try:
        current_user = get_current_user()
        
        # Get campaign
        campaign = BulkCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id
        ).first()
        
        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404
        
        # Check if campaign is editable
        if campaign.status not in ['draft']:
            return jsonify({'success': False, 'error': 'Cannot remove attachments from sent campaign'}), 400
        
        # Remove attachment
        campaign.remove_attachment(filename)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Attachment removed successfully'
        }), 200
        
    except Exception as e:
        logger.error(f"Error removing campaign attachment: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500
