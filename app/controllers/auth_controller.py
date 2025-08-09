"""
Authentication Controller
Handles user authentication, registration, and session management
"""

from datetime import datetime
from flask import request, jsonify, session
from flask_login import login_user, logout_user, current_user
from werkzeug.security import check_password_hash
from app.models import User
from app.database import db
from app.utils.validators import validate_email, validate_password
from app.utils.jwt_utils import generate_token, verify_token as verify_jwt_token
import re

class AuthController:
    """Authentication controller for user management"""
    
    @staticmethod
    def register():
        """Register a new user"""
        try:
            data = request.get_json()
            
            # Validate required fields
            if not data or not all(k in data for k in ('username', 'email', 'password')):
                return jsonify({'error': 'Missing required fields'}), 400
            
            username = data['username'].strip()
            email = data['email'].strip().lower()
            password = data['password']
            
            # Validate input
            if not username or len(username) < 3:
                return jsonify({'error': 'Username must be at least 3 characters'}), 400
            
            if not validate_email(email):
                return jsonify({'error': 'Invalid email format'}), 400
            
            if not validate_password(password):
                return jsonify({'error': 'Password must be at least 8 characters with uppercase, lowercase, and number'}), 400
            
            # Check if user already exists
            if User.query.filter_by(email=email).first():
                return jsonify({'error': 'Email already registered'}), 409
            
            if User.query.filter_by(username=username).first():
                return jsonify({'error': 'Username already taken'}), 409
            
            # Create new user
            user = User(
                username=username,
                email=email,
                is_active=True
            )
            user.set_password(password)
            
            db.session.add(user)
            db.session.commit()
            
            # Generate token
            token = generate_token(user.id)
            
            return jsonify({
                'message': 'User registered successfully',
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'is_admin': user.is_admin
                },
                'token': token
            }), 201
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Registration failed: {str(e)}'}), 500
    
    @staticmethod
    def login():
        """Authenticate user and create session"""
        try:
            data = request.get_json()
            
            if not data or not all(k in data for k in ('email', 'password')):
                return jsonify({'error': 'Email and password required'}), 400
            
            email = data['email'].strip().lower()
            password = data['password']
            
            # Find user
            user = User.query.filter_by(email=email).first()
            
            if not user or not user.check_password(password):
                return jsonify({'error': 'Invalid email or password'}), 401
            
            if not user.is_active:
                return jsonify({'error': 'Account is deactivated'}), 401
            
            # Login user
            login_user(user, remember=data.get('remember', False))
            
            # Generate token
            token = generate_token(user.id)
            
            # Update last login
            user.update_last_login()
            db.session.commit()
            
            return jsonify({
                'success': True,
                'message': 'Login successful',
                'data': {
                    'user': {
                        'id': user.id,
                        'username': user.username,
                        'email': user.email,
                        'is_admin': user.is_admin,
                        'last_login': user.last_login.isoformat() if user.last_login else None
                    },
                    'tokens': {
                        'access_token': token,
                        'refresh_token': token,  # For now, use same token
                        'token_type': 'Bearer',
                        'expires_in': 3600
                    }
                },
                'token': token  # Keep for backward compatibility
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Login failed: {str(e)}'}), 500
    
    @staticmethod
    def logout():
        """Logout current user"""
        try:
            logout_user()
            session.clear()
            return jsonify({'message': 'Logout successful'}), 200
        except Exception as e:
            return jsonify({'error': f'Logout failed: {str(e)}'}), 500
    
    @staticmethod
    def get_current_user():
        """Get current authenticated user"""
        try:
            if current_user.is_authenticated:
                return jsonify({
                    'success': True,
                    'data': {
                        'id': current_user.id,
                        'username': current_user.username,
                        'email': current_user.email,
                        'is_admin': current_user.is_admin,
                        'last_login': current_user.last_login.isoformat() if current_user.last_login else None,
                        'created_at': current_user.created_at.isoformat()
                    }
                }), 200
            else:
                return jsonify({'success': False, 'error': 'Not authenticated'}), 401
        except Exception as e:
            return jsonify({'success': False, 'error': f'Failed to get user: {str(e)}'}), 500
    
    @staticmethod
    def verify_token():
        """Verify JWT token"""
        try:
            token = request.headers.get('Authorization')
            if not token:
                return jsonify({'error': 'No token provided'}), 401
            
            # Remove 'Bearer ' prefix if present
            if token.startswith('Bearer '):
                token = token[7:]
            
            user_id = verify_jwt_token(token)
            if not user_id:
                return jsonify({'error': 'Invalid token'}), 401
            
            user = User.query.get(user_id)
            if not user or not user.is_active:
                return jsonify({'error': 'User not found or inactive'}), 401
            
            return jsonify({
                'valid': True,
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'is_admin': user.is_admin
                }
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Token verification failed: {str(e)}'}), 500
    
    @staticmethod
    def change_password():
        """Change user password"""
        try:
            if not current_user.is_authenticated:
                return jsonify({'error': 'Authentication required'}), 401
            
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
    def test_endpoint():
        """Test endpoint for debugging"""
        print("🧪 Test endpoint called!")
        return jsonify({
            'success': True,
            'message': 'Backend is working!',
            'timestamp': datetime.utcnow().isoformat(),
            'routes_registered': True
        }), 200
