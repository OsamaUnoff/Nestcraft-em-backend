"""
Single Email Routes
API endpoints for individual email management and sending
"""

import logging
import uuid
from flask import Blueprint, request, jsonify
from app.utils.jwt_utils import jwt_required, get_current_user
from app.database import db
from app.models.single_email import StandaloneEmail
from app.models.smtp import SMTPAccount
from app.services.single_email_service import SingleEmailService

logger = logging.getLogger(__name__)
single_email_bp = Blueprint('single_emails', __name__)

@single_email_bp.route('', methods=['GET'])
@jwt_required
def get_single_emails():
    """Get all single emails for current user with pagination and filtering"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401
        
        # Get query parameters
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 20, type=int), 100)
        status = request.args.get('status')
        search = request.args.get('search')
        
        # Get paginated emails
        pagination = StandaloneEmail.get_user_emails(
            user_id=current_user.id,
            page=page,
            per_page=per_page,
            status=status,
            search=search
        )

        # Get statistics
        stats = StandaloneEmail.get_stats(current_user.id)
        
        return jsonify({
            'success': True,
            'data': {
                'emails': [email.to_summary_dict() for email in pagination.items],
                'pagination': {
                    'page': pagination.page,
                    'pages': pagination.pages,
                    'per_page': pagination.per_page,
                    'total': pagination.total,
                    'has_next': pagination.has_next,
                    'has_prev': pagination.has_prev
                },
                'stats': stats
            }
        })
        
    except Exception as e:
        logger.error(f"Error fetching single emails: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to fetch emails'
        }), 500

@single_email_bp.route('/<int:email_id>', methods=['GET'])
@jwt_required
def get_single_email(email_id):
    """Get a specific single email"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401
        
        email = StandaloneEmail.query.filter_by(
            id=email_id,
            user_id=current_user.id
        ).first()
        
        if not email:
            return jsonify({'success': False, 'error': 'Email not found'}), 404
        
        return jsonify({
            'success': True,
            'data': email.to_dict()
        })
        
    except Exception as e:
        logger.error(f"Error fetching single email {email_id}: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to fetch email'
        }), 500

@single_email_bp.route('', methods=['POST'])
@jwt_required
def create_single_email():
    """Create a new single email"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401
        
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        # Validate required fields
        required_fields = ['recipient_email', 'subject', 'body', 'smtp_account_id']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'success': False, 'error': f'{field} is required'}), 400
        
        # Validate SMTP account belongs to user
        smtp_account = SMTPAccount.query.filter_by(
            id=data['smtp_account_id'],
            user_id=current_user.id
        ).first()
        
        if not smtp_account:
            return jsonify({'success': False, 'error': 'SMTP account not found'}), 404
        
        # Generate tracking ID
        tracking_id = str(uuid.uuid4())
        
        # Create new email
        new_email = StandaloneEmail(
            user_id=current_user.id,
            recipient_email=data['recipient_email'].strip(),
            recipient_name=data.get('recipient_name', '').strip() or None,
            subject=data['subject'].strip(),
            body=data['body'],
            from_name=data.get('from_name', smtp_account.name or current_user.first_name or 'User').strip(),
            from_email=data.get('from_email', smtp_account.email).strip(),
            reply_to=data.get('reply_to', '').strip() or None,
            smtp_account_id=data['smtp_account_id'],
            priority=data.get('priority', 'normal'),
            tracking_id=tracking_id,
            status='draft'
        )
        
        db.session.add(new_email)
        db.session.commit()
        
        logger.info(f"Single email created: {new_email.id} by user {current_user.id}")
        
        return jsonify({
            'success': True,
            'data': new_email.to_dict(),
            'message': 'Email created successfully'
        }), 201
        
    except Exception as e:
        logger.error(f"Error creating single email: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': 'Failed to create email'
        }), 500

@single_email_bp.route('/<int:email_id>', methods=['PUT'])
@jwt_required
def update_single_email(email_id):
    """Update a single email"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401
        
        email = StandaloneEmail.query.filter_by(
            id=email_id,
            user_id=current_user.id
        ).first()
        
        if not email:
            return jsonify({'success': False, 'error': 'Email not found'}), 404
        
        # Don't allow editing sent emails
        if email.status == 'sent':
            return jsonify({'success': False, 'error': 'Cannot edit sent emails'}), 400
        
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        # Update fields
        if 'recipient_email' in data:
            email.recipient_email = data['recipient_email'].strip()
        if 'recipient_name' in data:
            email.recipient_name = data['recipient_name'].strip() or None
        if 'subject' in data:
            email.subject = data['subject'].strip()
        if 'body' in data:
            email.body = data['body']
        if 'from_name' in data:
            email.from_name = data['from_name'].strip()
        if 'from_email' in data:
            email.from_email = data['from_email'].strip()
        if 'reply_to' in data:
            email.reply_to = data['reply_to'].strip() or None
        if 'priority' in data:
            email.priority = data['priority']
        
        # Validate and update SMTP account if provided
        if 'smtp_account_id' in data:
            smtp_account = SMTPAccount.query.filter_by(
                id=data['smtp_account_id'],
                user_id=current_user.id
            ).first()
            
            if not smtp_account:
                return jsonify({'success': False, 'error': 'SMTP account not found'}), 404
            
            email.smtp_account_id = data['smtp_account_id']
        
        db.session.commit()
        
        logger.info(f"Single email updated: {email.id} by user {current_user.id}")
        
        return jsonify({
            'success': True,
            'data': email.to_dict(),
            'message': 'Email updated successfully'
        })
        
    except Exception as e:
        logger.error(f"Error updating single email {email_id}: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': 'Failed to update email'
        }), 500

@single_email_bp.route('/<int:email_id>', methods=['DELETE'])
@jwt_required
def delete_single_email(email_id):
    """Delete a single email"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401
        
        email = StandaloneEmail.query.filter_by(
            id=email_id,
            user_id=current_user.id
        ).first()
        
        if not email:
            return jsonify({'success': False, 'error': 'Email not found'}), 404
        
        # Don't allow deleting emails that are currently being sent
        if email.status == 'sending':
            return jsonify({'success': False, 'error': 'Cannot delete email while sending'}), 400
        
        db.session.delete(email)
        db.session.commit()
        
        logger.info(f"Single email deleted: {email_id} by user {current_user.id}")
        
        return jsonify({
            'success': True,
            'message': 'Email deleted successfully'
        })
        
    except Exception as e:
        logger.error(f"Error deleting single email {email_id}: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': 'Failed to delete email'
        }), 500

@single_email_bp.route('/<int:email_id>/send', methods=['POST'])
@jwt_required
def send_single_email(email_id):
    """Send a single email"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401
        
        email = StandaloneEmail.query.filter_by(
            id=email_id,
            user_id=current_user.id
        ).first()
        
        if not email:
            return jsonify({'success': False, 'error': 'Email not found'}), 404
        
        # Check if email is already sent
        if email.status == 'sent':
            return jsonify({'success': False, 'error': 'Email already sent'}), 400
        
        # Check if email is currently being sent
        if email.status == 'sending':
            return jsonify({'success': False, 'error': 'Email is currently being sent'}), 400
        
        # Send the email using the service
        email_service = SingleEmailService()
        success, error_message = email_service.send_email(email)
        
        if success:
            return jsonify({
                'success': True,
                'data': email.to_dict(),
                'message': 'Email sent successfully'
            })
        else:
            return jsonify({
                'success': False,
                'error': error_message or 'Failed to send email'
            }), 500
        
    except Exception as e:
        logger.error(f"Error sending single email {email_id}: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Failed to send email'
        }), 500

@single_email_bp.route('/send-now', methods=['POST'])
@jwt_required
def create_and_send_email():
    """Create and immediately send a single email"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'User not found'}), 401
        
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        # Validate required fields
        required_fields = ['recipient_email', 'subject', 'body', 'smtp_account_id']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'success': False, 'error': f'{field} is required'}), 400
        
        # Validate SMTP account
        smtp_account = SMTPAccount.query.filter_by(
            id=data['smtp_account_id'],
            user_id=current_user.id
        ).first()
        
        if not smtp_account:
            return jsonify({'success': False, 'error': 'SMTP account not found'}), 404
        
        # Create email
        tracking_id = str(uuid.uuid4())
        
        new_email = StandaloneEmail(
            user_id=current_user.id,
            recipient_email=data['recipient_email'].strip(),
            recipient_name=data.get('recipient_name', '').strip() or None,
            subject=data['subject'].strip(),
            body=data['body'],
            from_name=data.get('from_name', smtp_account.name or current_user.first_name or 'User').strip(),
            from_email=data.get('from_email', smtp_account.email).strip(),
            reply_to=data.get('reply_to', '').strip() or None,
            smtp_account_id=data['smtp_account_id'],
            priority=data.get('priority', 'normal'),
            tracking_id=tracking_id,
            status='draft'
        )
        
        db.session.add(new_email)
        db.session.commit()
        
        # Send immediately
        email_service = SingleEmailService()
        success, error_message = email_service.send_email(new_email)
        
        if success:
            return jsonify({
                'success': True,
                'data': new_email.to_dict(),
                'message': 'Email created and sent successfully'
            }), 201
        else:
            return jsonify({
                'success': False,
                'data': new_email.to_dict(),
                'error': error_message or 'Email created but failed to send'
            }), 500
        
    except Exception as e:
        logger.error(f"Error creating and sending email: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': 'Failed to create and send email'
        }), 500
