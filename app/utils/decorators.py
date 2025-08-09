"""
Custom Decorators
Decorators for error handling, rate limiting, and other functionality
"""

from functools import wraps
from flask import jsonify, request, current_app
from flask_login import current_user
import time
import logging

logger = logging.getLogger(__name__)

def handle_errors(f):
    """
    Decorator to handle errors in API routes
    
    Args:
        f: Function to decorate
        
    Returns:
        Decorated function
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except Exception as e:
            logger.error(f"Error in {f.__name__}: {str(e)}")
            return jsonify({
                'success': False,
                'error': 'Internal server error',
                'message': str(e)
            }), 500
    return decorated_function

def rate_limit(requests_per_minute=60):
    """
    Rate limiting decorator
    
    Args:
        requests_per_minute (int): Maximum requests per minute
        
    Returns:
        Decorated function
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return jsonify({
                    'success': False,
                    'error': 'Authentication required'
                }), 401
            
            # Simple rate limiting using user ID
            user_id = current_user.id
            current_time = time.time()
            
            # This is a simple implementation - in production, use Redis or similar
            if not hasattr(current_app, 'rate_limit_store'):
                current_app.rate_limit_store = {}
            
            if user_id not in current_app.rate_limit_store:
                current_app.rate_limit_store[user_id] = []
            
            # Clean old requests
            current_app.rate_limit_store[user_id] = [
                req_time for req_time in current_app.rate_limit_store[user_id]
                if current_time - req_time < 60
            ]
            
            # Check if limit exceeded
            if len(current_app.rate_limit_store[user_id]) >= requests_per_minute:
                return jsonify({
                    'success': False,
                    'error': 'Rate limit exceeded',
                    'message': f'Maximum {requests_per_minute} requests per minute'
                }), 429
            
            # Add current request
            current_app.rate_limit_store[user_id].append(current_time)
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def require_json(f):
    """
    Decorator to require JSON content type
    
    Args:
        f: Function to decorate
        
    Returns:
        Decorated function
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not request.is_json:
            return jsonify({
                'success': False,
                'error': 'Content-Type must be application/json'
            }), 400
        return f(*args, **kwargs)
    return decorated_function

def validate_required_fields(required_fields):
    """
    Decorator to validate required fields in request
    
    Args:
        required_fields (list): List of required field names
        
    Returns:
        Decorated function
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            data = request.get_json() if request.is_json else request.form
            
            missing_fields = []
            for field in required_fields:
                if field not in data or not data[field]:
                    missing_fields.append(field)
            
            if missing_fields:
                return jsonify({
                    'success': False,
                    'error': 'Missing required fields',
                    'missing_fields': missing_fields
                }), 400
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def log_request(f):
    """
    Decorator to log API requests
    
    Args:
        f: Function to decorate
        
    Returns:
        Decorated function
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        start_time = time.time()
        
        # Log request
        logger.info(f"Request: {request.method} {request.path} - User: {current_user.id if current_user.is_authenticated else 'Anonymous'}")
        
        # Execute function
        result = f(*args, **kwargs)
        
        # Log response time
        end_time = time.time()
        response_time = end_time - start_time
        logger.info(f"Response: {request.method} {request.path} - Time: {response_time:.3f}s")
        
        return result
    return decorated_function 