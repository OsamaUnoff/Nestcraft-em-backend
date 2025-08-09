"""
JWT Token Utilities
Handles JWT token generation, validation, and management
"""

import jwt
from datetime import datetime, timedelta
from flask import current_app
from functools import wraps
from flask import request, jsonify
from app.models import User

def generate_token(user_id, expires_in=24):
    """Generate JWT token for user"""
    try:
        payload = {
            'user_id': user_id,
            'type': 'access',
            'exp': datetime.utcnow() + timedelta(hours=expires_in),
            'iat': datetime.utcnow()
        }

        secret_key = current_app.config.get('SECRET_KEY', 'default-secret-key')
        token = jwt.encode(payload, secret_key, algorithm='HS256')

        return token
    except Exception as e:
        return None

def verify_token(token):
    """Verify JWT token and return user_id"""
    try:
        secret_key = current_app.config.get('SECRET_KEY', 'default-secret-key')
        payload = jwt.decode(token, secret_key, algorithms=['HS256'])

        return payload.get('user_id')
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None
    except Exception as e:
        return None

class JWTManager:
    """JWT Token Manager"""
    
    @staticmethod
    def generate_tokens(user_id):
        """
        Generate access and refresh tokens for a user
        
        Args:
            user_id (int): User ID
            
        Returns:
            dict: Dictionary containing access_token and refresh_token
        """
        now = datetime.utcnow()
        
        # Access token payload (expires in 1 hour)
        access_payload = {
            'user_id': user_id,
            'type': 'access',
            'iat': now,
            'exp': now + timedelta(hours=1)
        }
        
        # Refresh token payload (expires in 30 days)
        refresh_payload = {
            'user_id': user_id,
            'type': 'refresh',
            'iat': now,
            'exp': now + timedelta(days=30)
        }
        
        # Generate tokens
        access_token = jwt.encode(
            access_payload,
            current_app.config['SECRET_KEY'],
            algorithm='HS256'
        )
        
        refresh_token = jwt.encode(
            refresh_payload,
            current_app.config['SECRET_KEY'],
            algorithm='HS256'
        )
        
        return {
            'access_token': access_token,
            'refresh_token': refresh_token,
            'expires_in': 3600,  # 1 hour in seconds
            'token_type': 'Bearer'
        }
    
    @staticmethod
    def decode_token(token):
        """
        Decode and validate a JWT token
        
        Args:
            token (str): JWT token
            
        Returns:
            dict: Decoded payload or None if invalid
        """
        try:
            payload = jwt.decode(
                token,
                current_app.config['SECRET_KEY'],
                algorithms=['HS256']
            )
            return payload
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None
    
    @staticmethod
    def refresh_access_token(refresh_token):
        """
        Generate a new access token using a refresh token
        
        Args:
            refresh_token (str): Valid refresh token
            
        Returns:
            dict: New access token or None if invalid
        """
        payload = JWTManager.decode_token(refresh_token)
        
        if not payload or payload.get('type') != 'refresh':
            return None
        
        # Verify user still exists and is active
        user = User.query.get(payload['user_id'])
        if not user or not user.is_active:
            return None
        
        # Generate new access token
        now = datetime.utcnow()
        access_payload = {
            'user_id': payload['user_id'],
            'type': 'access',
            'iat': now,
            'exp': now + timedelta(hours=1)
        }
        
        access_token = jwt.encode(
            access_payload,
            current_app.config['SECRET_KEY'],
            algorithm='HS256'
        )
        
        return {
            'access_token': access_token,
            'expires_in': 3600,
            'token_type': 'Bearer'
        }
    
    @staticmethod
    def get_user_from_token(token):
        """
        Get user object from a valid access token
        
        Args:
            token (str): JWT access token
            
        Returns:
            User: User object or None if invalid
        """
        payload = JWTManager.decode_token(token)
        
        if not payload or payload.get('type') != 'access':
            return None
        
        user = User.query.get(payload['user_id'])
        if not user or not user.is_active:
            return None
        
        return user

def jwt_required(f):
    """
    Decorator to require JWT authentication
    
    Args:
        f: Function to decorate
        
    Returns:
        Decorated function
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = None
        
        # Get token from Authorization header
        auth_header = request.headers.get('Authorization')
        if auth_header:
            try:
                token = auth_header.split(' ')[1]  # Bearer <token>
            except IndexError:
                return jsonify({
                    'success': False,
                    'error': 'Invalid authorization header format'
                }), 401
        
        if not token:
            return jsonify({
                'success': False,
                'error': 'Access token required'
            }), 401
        
        # Validate token and get user
        user = JWTManager.get_user_from_token(token)
        if not user:
            return jsonify({
                'success': False,
                'error': 'Invalid or expired token'
            }), 401
        
        # Add user to request context
        request.current_user = user
        
        return f(*args, **kwargs)
    
    return decorated_function

def get_current_user():
    """
    Get current user from request context
    
    Returns:
        User: Current user or None
    """
    return getattr(request, 'current_user', None)
