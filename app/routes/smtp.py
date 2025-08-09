"""
SMTP API Routes
Comprehensive SMTP account management with full CRUD functionality
"""

from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app.models import SMTPAccount
from app.database import db
from app.utils.decorators import handle_errors, require_json
from app.utils.jwt_utils import jwt_required, get_current_user
from sqlalchemy import desc, or_, and_, text
from datetime import datetime, timezone
import re

smtp_bp = Blueprint('smtp', __name__)

@smtp_bp.route('/accounts', methods=['GET'])
@jwt_required
@handle_errors
def get_smtp_accounts():
    """
    Get all SMTP accounts for current user with pagination and filtering
    """
    user = get_current_user()
    
    # Get query parameters
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 10, type=int)
    search = request.args.get('search', '', type=str)
    provider = request.args.get('provider', '', type=str)
    active_only = request.args.get('active_only', False, type=bool)
    
    # Build query
    query = SMTPAccount.query.filter_by(user_id=user.id)
    
    # Apply filters
    if search:
        search_filter = or_(
            SMTPAccount.name.ilike(f'%{search}%'),
            SMTPAccount.email.ilike(f'%{search}%'),
            SMTPAccount.smtp_server.ilike(f'%{search}%')
        )
        query = query.filter(search_filter)
    
    if provider:
        query = query.filter(SMTPAccount.provider == provider)
    
    if active_only:
        query = query.filter(SMTPAccount.is_active == True)
    
    # Order by default first, then by creation date
    query = query.order_by(desc(SMTPAccount.is_default), desc(SMTPAccount.created_at))
    
    # Paginate
    pagination = query.paginate(
        page=page, 
        per_page=limit, 
        error_out=False
    )
    
    accounts = [{
        'id': account.id,
        'name': account.name,
        'email': account.email,
        'provider': account.provider,
        'smtp_server': account.smtp_server,
        'smtp_port': account.smtp_port,
        'username': account.username,
        'use_tls': account.use_tls,
        'use_ssl': account.use_ssl,
        'is_active': account.is_active,
        'is_default': account.is_default,
        'daily_limit': account.daily_limit,
        'hourly_limit': account.hourly_limit,
        'created_at': account.created_at.isoformat(),
        'updated_at': account.updated_at.isoformat()
    } for account in pagination.items]
    
    return jsonify({
        'success': True,
        'data': {
            'accounts': accounts,
            'pagination': {
                'page': page,
                'pages': pagination.pages,
                'per_page': limit,
                'total': pagination.total,
                'has_next': pagination.has_next,
                'has_prev': pagination.has_prev
            }
        }
    }), 200

@smtp_bp.route('/accounts', methods=['POST'])
@jwt_required
@require_json
@handle_errors
def create_smtp_account():
    """
    Create a new SMTP account
    """
    user = get_current_user()
    data = request.get_json()

    # Validate required fields
    required_fields = ['name', 'email', 'password', 'smtp_server', 'smtp_port']
    for field in required_fields:
        if field not in data or not data[field]:
            return jsonify({
                'success': False,
                'error': f'{field} is required'
            }), 400

    # Validate email format
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(email_pattern, data['email']):
        return jsonify({
            'success': False,
            'error': 'Invalid email format'
        }), 400

    # Check if account with this email already exists for this user
    existing = SMTPAccount.query.filter_by(
        user_id=user.id,
        email=data['email']
    ).first()
    
    if existing:
        return jsonify({
            'success': False,
            'error': 'SMTP account with this email already exists'
        }), 409

    try:
        # Create new SMTP account
        new_account = SMTPAccount(
            user_id=user.id,
            name=data['name'],
            email=data['email'],
            smtp_server=data['smtp_server'],
            smtp_port=int(data['smtp_port']),
            username=data.get('username', data['email']),  # Use email as username if not provided
            use_tls=data.get('use_tls', True),
            use_ssl=data.get('use_ssl', False),
            provider=data.get('provider', 'custom'),
            daily_limit=data.get('daily_limit', 500),
            hourly_limit=data.get('hourly_limit', 50),
            is_default=data.get('is_default', False)
        )

        # If this is set as default, unset other defaults
        if new_account.is_default:
            SMTPAccount.query.filter_by(user_id=user.id, is_default=True).update({'is_default': False})

        # Set encrypted password
        new_account.set_password(data['password'])

        db.session.add(new_account)
        db.session.commit()

        return jsonify({
            'success': True,
            'data': new_account.to_dict(),
            'message': 'SMTP account created successfully'
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'Failed to create SMTP account: {str(e)}'
        }), 500

@smtp_bp.route('/providers', methods=['GET'])
@handle_errors
def get_smtp_providers():
    """
    Get list of supported SMTP providers
    """
    providers = {
        'gmail': {
            'name': 'Gmail',
            'smtp_server': 'smtp.gmail.com',
            'smtp_port': 587,
            'use_tls': True,
            'use_ssl': False,
            'description': 'Google Gmail SMTP',
            'setup_instructions': 'Use your Gmail address and App Password (not regular password)'
        },
        'outlook': {
            'name': 'Outlook/Hotmail',
            'smtp_server': 'smtp-mail.outlook.com',
            'smtp_port': 587,
            'use_tls': True,
            'use_ssl': False,
            'description': 'Microsoft Outlook SMTP',
            'setup_instructions': 'Use your Outlook.com or Hotmail address and password'
        },
        'yahoo': {
            'name': 'Yahoo Mail',
            'smtp_server': 'smtp.mail.yahoo.com',
            'smtp_port': 587,
            'use_tls': True,
            'use_ssl': False,
            'description': 'Yahoo Mail SMTP',
            'setup_instructions': 'Use your Yahoo address and App Password'
        },
        'hostinger': {
            'name': 'Hostinger',
            'smtp_server': 'smtp.hostinger.com',
            'smtp_port': 587,
            'use_tls': True,
            'use_ssl': False,
            'description': 'Hostinger Email SMTP',
            'setup_instructions': 'Use your Hostinger email address and password'
        },
        'custom': {
            'name': 'Custom SMTP',
            'smtp_server': '',
            'smtp_port': 587,
            'use_tls': True,
            'use_ssl': False,
            'description': 'Custom SMTP server configuration',
            'setup_instructions': 'Enter your custom SMTP server details'
        }
    }

    return jsonify({
        'success': True,
        'data': providers
    })

@smtp_bp.route('/accounts/<int:account_id>', methods=['PUT'])
@jwt_required
@require_json
@handle_errors
def update_smtp_account(account_id):
    """
    Update an existing SMTP account
    """
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        data = request.get_json()

        # Find the account
        account = SMTPAccount.query.filter_by(
            id=account_id,
            user_id=current_user.id
        ).first()

        if not account:
            return jsonify({
                'success': False,
                'error': 'SMTP account not found'
            }), 404

        # Update account fields (only fields that exist in the model)
        if 'name' in data:
            account.name = data['name']
        if 'email' in data:
            account.email = data['email']
        if 'username' in data:
            account.username = data['username']
        if 'password' in data:
            account.password = data['password']
        if 'smtp_server' in data:
            account.smtp_server = data['smtp_server']
        if 'smtp_port' in data:
            account.smtp_port = data['smtp_port']
        if 'use_tls' in data:
            account.use_tls = data['use_tls']
        if 'use_ssl' in data:
            account.use_ssl = data['use_ssl']
        if 'provider' in data:
            account.provider = data['provider']
        if 'is_active' in data:
            account.is_active = data['is_active']
        if 'daily_limit' in data:
            account.daily_limit = data['daily_limit']
        if 'hourly_limit' in data:
            account.hourly_limit = data['hourly_limit']

        # Update timestamp
        account.updated_at = datetime.now(timezone.utc)

        db.session.commit()

        return jsonify({
            'success': True,
            'data': {
                'account': {
                    'id': account.id,
                    'name': account.name,
                    'email': account.email,
                    'provider': account.provider,
                    'is_active': account.is_active,
                    'updated_at': account.updated_at.isoformat()
                }
            },
            'message': 'SMTP account updated successfully'
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'Failed to update SMTP account: {str(e)}'
        }), 500

@smtp_bp.route('/accounts/<int:account_id>', methods=['GET'])
@jwt_required
@handle_errors
def get_smtp_account(account_id):
    """
    Get details of a specific SMTP account
    """
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        # Find the account
        account = SMTPAccount.query.filter_by(
            id=account_id,
            user_id=current_user.id
        ).first()

        if not account:
            return jsonify({
                'success': False,
                'error': 'SMTP account not found'
            }), 404

        return jsonify({
            'success': True,
            'data': {
                'account': account.to_dict()
            }
        }), 200

    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to get SMTP account: {str(e)}'
        }), 500

@smtp_bp.route('/accounts/<int:account_id>', methods=['DELETE'])
@jwt_required
@handle_errors
def delete_smtp_account(account_id):
    """
    Delete an SMTP account
    """
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        # Find the account
        account = SMTPAccount.query.filter_by(
            id=account_id,
            user_id=current_user.id
        ).first()

        if not account:
            return jsonify({
                'success': False,
                'error': 'SMTP account not found'
            }), 404

        # Simple approach: try to delete and handle foreign key errors gracefully

        # Delete the account
        try:
            db.session.delete(account)
            db.session.commit()

            return jsonify({
                'success': True,
                'message': 'SMTP account deleted successfully'
            }), 200

        except Exception as db_error:
            db.session.rollback()
            error_str = str(db_error).lower()
            error_type = type(db_error).__name__.lower()

            print(f"Database error during deletion: {str(db_error)}")
            print(f"Error type: {type(db_error)}")
            print(f"Error string: {error_str}")

            # Check if it's a foreign key constraint error (multiple ways to detect)
            is_foreign_key_error = (
                'foreign key' in error_str or
                'constraint' in error_str or
                'integrity' in error_str or
                'cannot delete' in error_str or
                'referenced' in error_str or
                'violates' in error_str or
                'programmingerror' in error_type or
                '1451' in error_str or  # MySQL foreign key constraint error code
                'f405' in error_str     # SQLAlchemy foreign key error code
            )

            if is_foreign_key_error:
                return jsonify({
                    'success': False,
                    'error': 'Cannot delete SMTP account because it is being used by one or more campaigns. Please delete or update those campaigns first, or contact support for assistance.',
                    'error_type': 'foreign_key_constraint'
                }), 400
            else:
                return jsonify({
                    'success': False,
                    'error': f'Database error: {str(db_error)}'
                }), 500

    except Exception as e:
        db.session.rollback()
        print(f"General error during deletion: {str(e)}")
        print(f"Error type: {type(e)}")
        return jsonify({
            'success': False,
            'error': f'Failed to delete SMTP account: {str(e)}'
        }), 500

@smtp_bp.route('/accounts/<int:account_id>/test', methods=['POST'])
@jwt_required
@handle_errors
def test_smtp_connection(account_id):
    """
    Test SMTP connection for a specific account with enhanced error handling
    """
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        # Find the account
        account = SMTPAccount.query.filter_by(
            id=account_id,
            user_id=current_user.id
        ).first()

        if not account:
            return jsonify({
                'success': False,
                'error': 'SMTP account not found'
            }), 404

        # Enhanced SMTP connection test
        import smtplib
        import ssl
        import socket

        try:
            # Create SSL context with more permissive settings
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            
            # Get decrypted password
            password = account.get_password()
            
            # Test different connection methods
            connection_methods = []
            
            # Method 1: TLS on port 587 (most common)
            if account.use_tls and not account.use_ssl:
                connection_methods.append({
                    'name': 'TLS on port 587',
                    'port': 587,
                    'use_ssl': False,
                    'use_tls': True
                })
            
            # Method 2: SSL on port 465 (alternative)
            if account.use_ssl:
                connection_methods.append({
                    'name': 'SSL on port 465',
                    'port': 465,
                    'use_ssl': True,
                    'use_tls': False
                })
            
            # Method 3: Original settings
            connection_methods.append({
                'name': 'Original settings',
                'port': account.smtp_port,
                'use_ssl': account.use_ssl,
                'use_tls': account.use_tls
            })
            
            # Method 4: Try port 587 with TLS (fallback)
            if account.smtp_port != 587:
                connection_methods.append({
                    'name': 'Port 587 with TLS',
                    'port': 587,
                    'use_ssl': False,
                    'use_tls': True
                })
            
            # Method 5: Try port 465 with SSL (fallback)
            if account.smtp_port != 465:
                connection_methods.append({
                    'name': 'Port 465 with SSL',
                    'port': 465,
                    'use_ssl': True,
                    'use_tls': False
                })

            last_error = None
            
            for method in connection_methods:
                try:
                    if method['use_ssl']:
                        # SSL connection
                        server = smtplib.SMTP_SSL(account.smtp_server, method['port'], context=context, timeout=30)
                    else:
                        # Regular connection
                        server = smtplib.SMTP(account.smtp_server, method['port'], timeout=30)
                        if method['use_tls']:
                            server.starttls(context=context)
                    
                    # Login to verify credentials
                    server.login(account.email, password)
                    server.quit()
                    
                    # If we get here, connection was successful
                    return jsonify({
                        'success': True,
                        'data': {
                            'account_id': account_id,
                            'test_result': 'success',
                            'message': f"Connection successful using {method['name']}",
                            'working_config': method
                        }
                    }), 200
                    
                except Exception as e:
                    last_error = str(e)
                    continue
            
            # If all methods failed, return the last error
            return jsonify({
                'success': False,
                'data': {
                    'account_id': account_id,
                    'test_result': 'failed',
                    'message': f'All connection methods failed. Last error: {last_error}',
                    'tried_methods': connection_methods
                }
            }), 400

        except Exception as smtp_error:
            return jsonify({
                'success': False,
                'data': {
                    'account_id': account_id,
                    'test_result': 'failed',
                    'message': f'SMTP connection failed: {str(smtp_error)}'
                }
            }), 400

    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to test SMTP connection: {str(e)}'
        }), 500
