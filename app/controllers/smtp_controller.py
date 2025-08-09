"""
SMTP Controller
Handles SMTP account management and email sending operations
"""

from flask import request, jsonify
from flask_login import login_required, current_user
from app.models import SMTPAccount, Connection
from app.database import db
from app.services.smtp_service import SMTPService
from app.utils.validators import validate_email
import smtplib
import ssl

class SMTPController:
    """SMTP controller for email account management"""
    
    @staticmethod
    @login_required
    def get_accounts():
        """Get all SMTP accounts for current user"""
        try:
            accounts = SMTPAccount.query.filter_by(user_id=current_user.id).all()
            
            return jsonify({
                'accounts': [{
                    'id': account.id,
                    'name': account.name,
                    'email': account.email,
                    'provider': account.provider,
                    'smtp_server': account.smtp_server,
                    'smtp_port': account.smtp_port,
                    'use_tls': account.use_tls,
                    'is_active': account.is_active,
                    'created_at': account.created_at.isoformat(),
                    'last_used': account.last_used.isoformat() if account.last_used else None
                } for account in accounts]
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get SMTP accounts: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def create_account():
        """Create new SMTP account"""
        try:
            data = request.get_json()
            
            # Validate required fields
            required_fields = ['name', 'email', 'password', 'provider', 'smtp_server', 'smtp_port']
            if not data or not all(k in data for k in required_fields):
                return jsonify({'error': 'Missing required fields'}), 400
            
            # Validate email
            if not validate_email(data['email']):
                return jsonify({'error': 'Invalid email format'}), 400
            
            # Check if account already exists
            existing = SMTPAccount.query.filter_by(
                user_id=current_user.id,
                email=data['email']
            ).first()
            
            if existing:
                return jsonify({'error': 'SMTP account with this email already exists'}), 409
            
            # Create new SMTP account
            account = SMTPAccount(
                user_id=current_user.id,
                name=data['name'],
                email=data['email'],
                provider=data['provider'],
                smtp_server=data['smtp_server'],
                smtp_port=int(data['smtp_port']),
                use_tls=data.get('use_tls', True),
                is_active=True
            )
            account.set_password(data['password'])
            
            db.session.add(account)
            db.session.commit()
            
            return jsonify({
                'message': 'SMTP account created successfully',
                'account': {
                    'id': account.id,
                    'name': account.name,
                    'email': account.email,
                    'provider': account.provider,
                    'smtp_server': account.smtp_server,
                    'smtp_port': account.smtp_port,
                    'use_tls': account.use_tls,
                    'is_active': account.is_active
                }
            }), 201
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to create SMTP account: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def update_account(account_id):
        """Update SMTP account"""
        try:
            account = SMTPAccount.query.filter_by(
                id=account_id,
                user_id=current_user.id
            ).first()
            
            if not account:
                return jsonify({'error': 'SMTP account not found'}), 404
            
            data = request.get_json()
            if not data:
                return jsonify({'error': 'No data provided'}), 400
            
            # Update fields
            if 'name' in data:
                account.name = data['name']
            if 'email' in data:
                if not validate_email(data['email']):
                    return jsonify({'error': 'Invalid email format'}), 400
                account.email = data['email']
            if 'provider' in data:
                account.provider = data['provider']
            if 'smtp_server' in data:
                account.smtp_server = data['smtp_server']
            if 'smtp_port' in data:
                account.smtp_port = int(data['smtp_port'])
            if 'use_tls' in data:
                account.use_tls = data['use_tls']
            if 'is_active' in data:
                account.is_active = data['is_active']
            if 'password' in data:
                account.set_password(data['password'])
            
            db.session.commit()
            
            return jsonify({
                'message': 'SMTP account updated successfully',
                'account': {
                    'id': account.id,
                    'name': account.name,
                    'email': account.email,
                    'provider': account.provider,
                    'smtp_server': account.smtp_server,
                    'smtp_port': account.smtp_port,
                    'use_tls': account.use_tls,
                    'is_active': account.is_active
                }
            }), 200
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to update SMTP account: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def delete_account(account_id):
        """Delete SMTP account"""
        try:
            account = SMTPAccount.query.filter_by(
                id=account_id,
                user_id=current_user.id
            ).first()
            
            if not account:
                return jsonify({'error': 'SMTP account not found'}), 404
            
            db.session.delete(account)
            db.session.commit()
            
            return jsonify({'message': 'SMTP account deleted successfully'}), 200
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to delete SMTP account: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def test_connection(account_id):
        """Test SMTP connection"""
        try:
            account = SMTPAccount.query.filter_by(
                id=account_id,
                user_id=current_user.id
            ).first()
            
            if not account:
                return jsonify({'error': 'SMTP account not found'}), 404
            
            # Test connection using SMTPService
            smtp_service = SMTPService()
            success, message = smtp_service.test_connection(account)
            
            if success:
                # Update last used timestamp
                account.update_last_used()
                db.session.commit()
                
                return jsonify({
                    'success': True,
                    'message': 'SMTP connection successful'
                }), 200
            else:
                return jsonify({
                    'success': False,
                    'message': f'SMTP connection failed: {message}'
                }), 400
                
        except Exception as e:
            return jsonify({'error': f'Connection test failed: {str(e)}'}), 500
    
    @staticmethod
    def get_providers():
        """Get list of supported SMTP providers"""
        try:
            providers = [
                {
                    'name': 'Gmail',
                    'smtp_server': 'smtp.gmail.com',
                    'smtp_port': 587,
                    'use_tls': True,
                    'instructions': 'Use App Password instead of regular password'
                },
                {
                    'name': 'Outlook',
                    'smtp_server': 'smtp-mail.outlook.com',
                    'smtp_port': 587,
                    'use_tls': True,
                    'instructions': 'Use your regular Outlook password'
                },
                {
                    'name': 'Yahoo',
                    'smtp_server': 'smtp.mail.yahoo.com',
                    'smtp_port': 587,
                    'use_tls': True,
                    'instructions': 'Use App Password instead of regular password'
                },
                {
                    'name': 'Hostinger',
                    'smtp_server': 'smtp.hostinger.com',
                    'smtp_port': 587,
                    'use_tls': True,
                    'instructions': 'Use your email password'
                },
                {
                    'name': 'Custom',
                    'smtp_server': '',
                    'smtp_port': 587,
                    'use_tls': True,
                    'instructions': 'Enter your custom SMTP settings'
                }
            ]
            
            return jsonify({'providers': providers}), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get providers: {str(e)}'}), 500
