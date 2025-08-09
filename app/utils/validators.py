"""
Validation Functions
Custom validators for the application
"""

import re
from email_validator import validate_email as email_validator, EmailNotValidError

def validate_email(email):
    """
    Validate email address format
    
    Args:
        email (str): Email address to validate
        
    Returns:
        bool: True if valid, False otherwise
    """
    if not email or not isinstance(email, str):
        return False
    
    email = email.strip()
    if not email:
        return False
    
    try:
        # Use email-validator library for comprehensive validation
        email_validator(email)
        return True
    except EmailNotValidError:
        return False

def validate_phone(phone):
    """
    Validate phone number format
    
    Args:
        phone (str): Phone number to validate
        
    Returns:
        bool: True if valid, False otherwise
    """
    if not phone or not isinstance(phone, str):
        return False
    
    phone = phone.strip()
    if not phone:
        return False
    
    # Basic phone validation - allows various formats
    phone_pattern = re.compile(r'^[\+]?[1-9][\d]{0,15}$')
    return bool(phone_pattern.match(phone.replace(' ', '').replace('-', '').replace('(', '').replace(')', '')))

def validate_password(password):
    """
    Validate password strength
    
    Args:
        password (str): Password to validate
        
    Returns:
        dict: Validation result with success and errors
    """
    errors = []
    
    if not password or len(password) < 8:
        errors.append("Password must be at least 8 characters long")
    
    if not re.search(r'[A-Z]', password):
        errors.append("Password must contain at least one uppercase letter")
    
    if not re.search(r'[a-z]', password):
        errors.append("Password must contain at least one lowercase letter")
    
    if not re.search(r'\d', password):
        errors.append("Password must contain at least one number")
    
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        errors.append("Password must contain at least one special character")
    
    return {
        'valid': len(errors) == 0,
        'errors': errors
    }

def validate_username(username):
    """
    Validate username format
    
    Args:
        username (str): Username to validate
        
    Returns:
        dict: Validation result with success and errors
    """
    errors = []
    
    if not username or len(username) < 3:
        errors.append("Username must be at least 3 characters long")
    
    if len(username) > 80:
        errors.append("Username must be less than 80 characters")
    
    if not re.match(r'^[a-zA-Z0-9_.-]+$', username):
        errors.append("Username can only contain letters, numbers, dots, hyphens, and underscores")
    
    return {
        'valid': len(errors) == 0,
        'errors': errors
    } 