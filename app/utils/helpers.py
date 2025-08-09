"""
Helper Functions
Utility functions for the application
"""

import secrets
import string
from datetime import datetime, timezone

def generate_token(length=32):
    """
    Generate a secure random token
    
    Args:
        length (int): Length of the token
        
    Returns:
        str: Generated token
    """
    return secrets.token_urlsafe(length)

def format_datetime(dt, format_str="%Y-%m-%d %H:%M:%S"):
    """
    Format datetime object to string
    
    Args:
        dt (datetime): Datetime object
        format_str (str): Format string
        
    Returns:
        str: Formatted datetime string
    """
    if dt is None:
        return None
    
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    
    return dt.strftime(format_str)

def generate_password(length=12):
    """
    Generate a secure random password
    
    Args:
        length (int): Length of the password
        
    Returns:
        str: Generated password
    """
    characters = string.ascii_letters + string.digits + string.punctuation
    return ''.join(secrets.choice(characters) for _ in range(length))

def sanitize_filename(filename):
    """
    Sanitize filename for safe storage
    
    Args:
        filename (str): Original filename
        
    Returns:
        str: Sanitized filename
    """
    # Remove or replace unsafe characters
    unsafe_chars = ['<', '>', ':', '"', '|', '?', '*', '\\', '/']
    for char in unsafe_chars:
        filename = filename.replace(char, '_')
    
    # Limit length
    if len(filename) > 255:
        name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
        filename = name[:255-len(ext)-1] + '.' + ext
    
    return filename

def format_file_size(size_bytes):
    """
    Format file size in human readable format
    
    Args:
        size_bytes (int): Size in bytes
        
    Returns:
        str: Formatted size string
    """
    if size_bytes == 0:
        return "0B"
    
    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1
    
    return f"{size_bytes:.1f}{size_names[i]}"

def truncate_text(text, max_length=100, suffix="..."):
    """
    Truncate text to specified length
    
    Args:
        text (str): Text to truncate
        max_length (int): Maximum length
        suffix (str): Suffix to add if truncated
        
    Returns:
        str: Truncated text
    """
    if len(text) <= max_length:
        return text
    
    return text[:max_length-len(suffix)] + suffix 