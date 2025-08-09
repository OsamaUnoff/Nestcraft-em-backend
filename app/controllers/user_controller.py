"""
User Controller
Handles user management and profile operations
"""

from flask import request, jsonify
from flask_login import login_required, current_user
from app.models import User
from app.database import db
from app.utils.validators import validate_email, validate_password

class UserController:
    """User controller for user management"""
    
    @staticmethod
    @login_required
    def get_profile():
        """Get current user profile"""
        try:
            return jsonify({
                'user': {
                    'id': current_user.id,
                    'username': current_user.username,
                    'email': current_user.email,
                    'is_admin': current_user.is_admin,
                    'is_active': current_user.is_active,
                    'created_at': current_user.created_at.isoformat(),
                    'last_login': current_user.last_login.isoformat() if current_user.last_login else None
                }
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get profile: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def update_profile():
        """Update current user profile"""
        try:
            data = request.get_json()
            if not data:
                return jsonify({'error': 'No data provided'}), 400
            
            # Update username if provided
            if 'username' in data:
                username = data['username'].strip()
                if len(username) < 3:
                    return jsonify({'error': 'Username must be at least 3 characters'}), 400
                
                # Check if username is already taken by another user
                existing = User.query.filter_by(username=username)\
                    .filter(User.id != current_user.id).first()
                
                if existing:
                    return jsonify({'error': 'Username already taken'}), 409
                
                current_user.username = username
            
            # Update email if provided
            if 'email' in data:
                email = data['email'].strip().lower()
                if not validate_email(email):
                    return jsonify({'error': 'Invalid email format'}), 400
                
                # Check if email is already taken by another user
                existing = User.query.filter_by(email=email)\
                    .filter(User.id != current_user.id).first()
                
                if existing:
                    return jsonify({'error': 'Email already taken'}), 409
                
                current_user.email = email
            
            db.session.commit()
            
            return jsonify({
                'message': 'Profile updated successfully',
                'user': {
                    'id': current_user.id,
                    'username': current_user.username,
                    'email': current_user.email,
                    'is_admin': current_user.is_admin,
                    'is_active': current_user.is_active
                }
            }), 200
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to update profile: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def change_password():
        """Change user password"""
        try:
            data = request.get_json()
            if not data or not all(k in data for k in ('current_password', 'new_password')):
                return jsonify({'error': 'Current and new password required'}), 400
            
            current_password = data['current_password']
            new_password = data['new_password']
            
            # Verify current password
            if not current_user.check_password(current_password):
                return jsonify({'error': 'Current password is incorrect'}), 400
            
            # Validate new password
            if not validate_password(new_password):
                return jsonify({'error': 'New password must be at least 8 characters with uppercase, lowercase, and number'}), 400
            
            # Update password
            current_user.set_password(new_password)
            db.session.commit()
            
            return jsonify({'message': 'Password changed successfully'}), 200
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Password change failed: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def get_users():
        """Get all users (admin only)"""
        try:
            if not current_user.is_admin:
                return jsonify({'error': 'Admin access required'}), 403
            
            page = request.args.get('page', 1, type=int)
            per_page = request.args.get('per_page', 20, type=int)
            
            users = User.query.order_by(User.created_at.desc())\
                .paginate(page=page, per_page=per_page, error_out=False)
            
            return jsonify({
                'users': [{
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'is_admin': user.is_admin,
                    'is_active': user.is_active,
                    'created_at': user.created_at.isoformat(),
                    'last_login': user.last_login.isoformat() if user.last_login else None
                } for user in users.items],
                'pagination': {
                    'page': users.page,
                    'pages': users.pages,
                    'per_page': users.per_page,
                    'total': users.total,
                    'has_next': users.has_next,
                    'has_prev': users.has_prev
                }
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get users: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def update_user(user_id):
        """Update user (admin only)"""
        try:
            if not current_user.is_admin:
                return jsonify({'error': 'Admin access required'}), 403
            
            user = User.query.get(user_id)
            if not user:
                return jsonify({'error': 'User not found'}), 404
            
            data = request.get_json()
            if not data:
                return jsonify({'error': 'No data provided'}), 400
            
            # Update fields
            if 'username' in data:
                username = data['username'].strip()
                if len(username) < 3:
                    return jsonify({'error': 'Username must be at least 3 characters'}), 400
                
                existing = User.query.filter_by(username=username)\
                    .filter(User.id != user_id).first()
                
                if existing:
                    return jsonify({'error': 'Username already taken'}), 409
                
                user.username = username
            
            if 'email' in data:
                email = data['email'].strip().lower()
                if not validate_email(email):
                    return jsonify({'error': 'Invalid email format'}), 400
                
                existing = User.query.filter_by(email=email)\
                    .filter(User.id != user_id).first()
                
                if existing:
                    return jsonify({'error': 'Email already taken'}), 409
                
                user.email = email
            
            if 'is_admin' in data:
                user.is_admin = bool(data['is_admin'])
            
            if 'is_active' in data:
                user.is_active = bool(data['is_active'])
            
            db.session.commit()
            
            return jsonify({
                'message': 'User updated successfully',
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'is_admin': user.is_admin,
                    'is_active': user.is_active
                }
            }), 200
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to update user: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def delete_user(user_id):
        """Delete user (admin only)"""
        try:
            if not current_user.is_admin:
                return jsonify({'error': 'Admin access required'}), 403
            
            if user_id == current_user.id:
                return jsonify({'error': 'Cannot delete your own account'}), 400
            
            user = User.query.get(user_id)
            if not user:
                return jsonify({'error': 'User not found'}), 404
            
            db.session.delete(user)
            db.session.commit()
            
            return jsonify({'message': 'User deleted successfully'}), 200
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to delete user: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def get_user_stats():
        """Get user statistics"""
        try:
            from app.models import SMTPAccount, BulkCampaign, RecipientList
            
            stats = {
                'smtp_accounts': SMTPAccount.query.filter_by(user_id=current_user.id).count(),
                'campaigns': BulkCampaign.query.filter_by(user_id=current_user.id).count(),
                'recipient_lists': RecipientList.query.filter_by(user_id=current_user.id).count(),
                'total_recipients': db.session.query(db.func.sum(RecipientList.recipient_count))\
                    .filter_by(user_id=current_user.id).scalar() or 0
            }
            
            # Get recent campaigns
            recent_campaigns = BulkCampaign.query.filter_by(user_id=current_user.id)\
                .order_by(BulkCampaign.created_at.desc()).limit(5).all()
            
            stats['recent_campaigns'] = [{
                'id': campaign.id,
                'name': campaign.name,
                'status': campaign.status,
                'created_at': campaign.created_at.isoformat()
            } for campaign in recent_campaigns]
            
            return jsonify({'stats': stats}), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get user stats: {str(e)}'}), 500
