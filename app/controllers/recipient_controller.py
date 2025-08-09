"""
Recipient Controller
Handles recipient and recipient list management
"""

from flask import request, jsonify
from flask_login import login_required, current_user
from app.models import RecipientList, Recipient
from app.database import db
from app.services.upload_service import UploadService
from app.utils.validators import validate_email
import json

class RecipientController:
    """Recipient controller for managing recipients and lists"""
    
    @staticmethod
    @login_required
    def get_lists():
        """Get all recipient lists for current user"""
        try:
            page = request.args.get('page', 1, type=int)
            per_page = request.args.get('per_page', 10, type=int)
            
            lists = RecipientList.query.filter_by(user_id=current_user.id)\
                .order_by(RecipientList.created_at.desc())\
                .paginate(page=page, per_page=per_page, error_out=False)
            
            return jsonify({
                'lists': [{
                    'id': list_item.id,
                    'name': list_item.name,
                    'description': list_item.description,
                    'recipient_count': list_item.recipient_count,
                    'created_at': list_item.created_at.isoformat(),
                    'updated_at': list_item.updated_at.isoformat()
                } for list_item in lists.items],
                'pagination': {
                    'page': lists.page,
                    'pages': lists.pages,
                    'per_page': lists.per_page,
                    'total': lists.total,
                    'has_next': lists.has_next,
                    'has_prev': lists.has_prev
                }
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get recipient lists: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def create_list():
        """Create new recipient list"""
        try:
            data = request.get_json()
            
            if not data or 'name' not in data:
                return jsonify({'error': 'List name is required'}), 400
            
            # Check if list name already exists for user
            existing = RecipientList.query.filter_by(
                user_id=current_user.id,
                name=data['name']
            ).first()
            
            if existing:
                return jsonify({'error': 'List name already exists'}), 409
            
            # Create new list
            recipient_list = RecipientList(
                user_id=current_user.id,
                name=data['name'],
                description=data.get('description', ''),
                recipient_count=0
            )
            
            db.session.add(recipient_list)
            db.session.commit()
            
            return jsonify({
                'message': 'Recipient list created successfully',
                'list': {
                    'id': recipient_list.id,
                    'name': recipient_list.name,
                    'description': recipient_list.description,
                    'recipient_count': recipient_list.recipient_count,
                    'created_at': recipient_list.created_at.isoformat()
                }
            }), 201
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to create recipient list: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def get_list(list_id):
        """Get specific recipient list with recipients"""
        try:
            recipient_list = RecipientList.query.filter_by(
                id=list_id,
                user_id=current_user.id
            ).first()
            
            if not recipient_list:
                return jsonify({'error': 'Recipient list not found'}), 404
            
            page = request.args.get('page', 1, type=int)
            per_page = request.args.get('per_page', 50, type=int)
            
            recipients = Recipient.query.filter_by(recipient_list_id=list_id)\
                .order_by(Recipient.created_at.desc())\
                .paginate(page=page, per_page=per_page, error_out=False)
            
            return jsonify({
                'list': {
                    'id': recipient_list.id,
                    'name': recipient_list.name,
                    'description': recipient_list.description,
                    'recipient_count': recipient_list.recipient_count,
                    'created_at': recipient_list.created_at.isoformat(),
                    'updated_at': recipient_list.updated_at.isoformat()
                },
                'recipients': [{
                    'id': recipient.id,
                    'email': recipient.email,
                    'name': recipient.name,
                    'custom_fields': recipient.custom_fields,
                    'is_active': recipient.is_active,
                    'created_at': recipient.created_at.isoformat()
                } for recipient in recipients.items],
                'pagination': {
                    'page': recipients.page,
                    'pages': recipients.pages,
                    'per_page': recipients.per_page,
                    'total': recipients.total,
                    'has_next': recipients.has_next,
                    'has_prev': recipients.has_prev
                }
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get recipient list: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def update_list(list_id):
        """Update recipient list"""
        try:
            recipient_list = RecipientList.query.filter_by(
                id=list_id,
                user_id=current_user.id
            ).first()
            
            if not recipient_list:
                return jsonify({'error': 'Recipient list not found'}), 404
            
            data = request.get_json()
            if not data:
                return jsonify({'error': 'No data provided'}), 400
            
            # Update fields
            if 'name' in data:
                # Check if new name already exists
                existing = RecipientList.query.filter_by(
                    user_id=current_user.id,
                    name=data['name']
                ).filter(RecipientList.id != list_id).first()
                
                if existing:
                    return jsonify({'error': 'List name already exists'}), 409
                
                recipient_list.name = data['name']
            
            if 'description' in data:
                recipient_list.description = data['description']
            
            db.session.commit()
            
            return jsonify({
                'message': 'Recipient list updated successfully',
                'list': {
                    'id': recipient_list.id,
                    'name': recipient_list.name,
                    'description': recipient_list.description,
                    'recipient_count': recipient_list.recipient_count
                }
            }), 200
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to update recipient list: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def delete_list(list_id):
        """Delete recipient list and all its recipients"""
        try:
            recipient_list = RecipientList.query.filter_by(
                id=list_id,
                user_id=current_user.id
            ).first()
            
            if not recipient_list:
                return jsonify({'error': 'Recipient list not found'}), 404
            
            # Delete all recipients in the list
            Recipient.query.filter_by(recipient_list_id=list_id).delete()
            
            # Delete the list
            db.session.delete(recipient_list)
            db.session.commit()
            
            return jsonify({'message': 'Recipient list deleted successfully'}), 200
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to delete recipient list: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def add_recipient(list_id):
        """Add single recipient to list"""
        try:
            recipient_list = RecipientList.query.filter_by(
                id=list_id,
                user_id=current_user.id
            ).first()
            
            if not recipient_list:
                return jsonify({'error': 'Recipient list not found'}), 404
            
            data = request.get_json()
            if not data or 'email' not in data:
                return jsonify({'error': 'Email is required'}), 400
            
            email = data['email'].strip().lower()
            
            if not validate_email(email):
                return jsonify({'error': 'Invalid email format'}), 400
            
            # Check if recipient already exists in this list
            existing = Recipient.query.filter_by(
                recipient_list_id=list_id,
                email=email
            ).first()
            
            if existing:
                return jsonify({'error': 'Recipient already exists in this list'}), 409
            
            # Create new recipient
            recipient = Recipient(
                recipient_list_id=list_id,
                email=email,
                name=data.get('name', ''),
                custom_fields=data.get('custom_fields', {}),
                is_active=True
            )
            
            db.session.add(recipient)
            
            # Update list count
            recipient_list.recipient_count += 1
            
            db.session.commit()
            
            return jsonify({
                'message': 'Recipient added successfully',
                'recipient': {
                    'id': recipient.id,
                    'email': recipient.email,
                    'name': recipient.name,
                    'custom_fields': recipient.custom_fields,
                    'is_active': recipient.is_active
                }
            }), 201
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to add recipient: {str(e)}'}), 500
