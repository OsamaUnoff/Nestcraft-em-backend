"""
File Upload Utility
Handles file uploads for campaign attachments
"""

import os
import uuid
import mimetypes
from werkzeug.utils import secure_filename
from flask import current_app
import shutil
from typing import Dict, List, Optional, Tuple
import magic  # python-magic for file type detection

class FileUploadManager:
    """Manages file uploads for campaign attachments"""
    
    # Allowed file types and their MIME types
    ALLOWED_EXTENSIONS = {
        # Images
        'png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp', 'svg', 'ico',
        # Documents
        'pdf', 'doc', 'docx', 'txt', 'rtf',
        # Spreadsheets
        'xls', 'xlsx', 'csv',
        # Presentations
        'ppt', 'pptx',
        # Archives
        'zip', 'rar', '7z',
        # Audio/Video (limited)
        'mp3', 'mp4', 'wav', 'avi', 'mov'
    }
    
    # Maximum file sizes (in bytes)
    MAX_FILE_SIZES = {
        'image': 10 * 1024 * 1024,  # 10MB for images
        'document': 25 * 1024 * 1024,  # 25MB for documents
        'spreadsheet': 10 * 1024 * 1024,  # 10MB for spreadsheets
        'presentation': 50 * 1024 * 1024,  # 50MB for presentations
        'archive': 100 * 1024 * 1024,  # 100MB for archives
        'media': 50 * 1024 * 1024,  # 50MB for audio/video
        'default': 10 * 1024 * 1024  # 10MB default
    }
    
    # File type categories
    FILE_CATEGORIES = {
        'image': ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp', 'svg', 'ico'],
        'document': ['pdf', 'doc', 'docx', 'txt', 'rtf'],
        'spreadsheet': ['xls', 'xlsx', 'csv'],
        'presentation': ['ppt', 'pptx'],
        'archive': ['zip', 'rar', '7z'],
        'media': ['mp3', 'mp4', 'wav', 'avi', 'mov']
    }
    
    def __init__(self, upload_folder: str = None):
        """Initialize file upload manager"""
        self.upload_folder = upload_folder or 'uploads'
        self.ensure_upload_directory()
    
    def ensure_upload_directory(self):
        """Ensure upload directory exists"""
        if not os.path.exists(self.upload_folder):
            os.makedirs(self.upload_folder, exist_ok=True)
        
        # Create subdirectories for different file types
        for category in self.FILE_CATEGORIES.keys():
            category_path = os.path.join(self.upload_folder, category)
            if not os.path.exists(category_path):
                os.makedirs(category_path, exist_ok=True)
    
    def allowed_file(self, filename: str) -> bool:
        """Check if file extension is allowed"""
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in self.ALLOWED_EXTENSIONS
    
    def get_file_category(self, filename: str) -> str:
        """Get file category based on extension"""
        if '.' not in filename:
            return 'default'
        
        extension = filename.rsplit('.', 1)[1].lower()
        
        for category, extensions in self.FILE_CATEGORIES.items():
            if extension in extensions:
                return category
        
        return 'default'
    
    def get_max_file_size(self, filename: str) -> int:
        """Get maximum file size for file type"""
        category = self.get_file_category(filename)
        return self.MAX_FILE_SIZES.get(category, self.MAX_FILE_SIZES['default'])
    
    def validate_file(self, file, filename: str) -> Tuple[bool, str]:
        """Validate uploaded file"""
        # Check file extension
        if not self.allowed_file(filename):
            return False, f"File type not allowed. Allowed types: {', '.join(self.ALLOWED_EXTENSIONS)}"
        
        # Check file size
        max_size = self.get_max_file_size(filename)
        if file.content_length and file.content_length > max_size:
            return False, f"File too large. Maximum size: {max_size // (1024*1024)}MB"
        
        # Check actual file type using magic numbers
        try:
            file.seek(0)
            file_content = file.read(2048)  # Read first 2KB for magic number detection
            file.seek(0)  # Reset file pointer
            
            mime_type = magic.from_buffer(file_content, mime=True)
            expected_mime = mimetypes.guess_type(filename)[0]
            
            if expected_mime and mime_type != expected_mime:
                return False, f"File type mismatch. Expected: {expected_mime}, Detected: {mime_type}"
                
        except Exception as e:
            # If magic detection fails, continue with extension-based validation
            pass
        
        return True, "File is valid"
    
    def save_file(self, file, filename: str = None, campaign_id: int = None) -> Dict:
        """Save uploaded file and return metadata"""
        if filename is None:
            filename = secure_filename(file.filename)
        
        # Validate file
        is_valid, message = self.validate_file(file, filename)
        if not is_valid:
            raise ValueError(message)
        
        # Generate unique filename
        file_id = str(uuid.uuid4())
        name, ext = os.path.splitext(filename)
        unique_filename = f"{file_id}_{name}{ext}"
        
        # Determine category and path
        category = self.get_file_category(filename)
        category_path = os.path.join(self.upload_folder, category)
        file_path = os.path.join(category_path, unique_filename)
        
        # Save file
        file.save(file_path)
        
        # Get file size
        file_size = os.path.getsize(file_path)
        
        # Get MIME type
        mime_type = mimetypes.guess_type(filename)[0] or 'application/octet-stream'
        
        # Create metadata
        metadata = {
            'original_filename': filename,
            'stored_filename': unique_filename,
            'file_path': file_path,
            'file_size': file_size,
            'mime_type': mime_type,
            'category': category,
            'campaign_id': campaign_id,
            'uploaded_at': None  # Will be set by database
        }
        
        return metadata
    
    def delete_file(self, file_path: str) -> bool:
        """Delete file from storage"""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                return True
            return False
        except Exception:
            return False
    
    def get_file_info(self, file_path: str) -> Optional[Dict]:
        """Get file information"""
        if not os.path.exists(file_path):
            return None
        
        try:
            stat = os.stat(file_path)
            filename = os.path.basename(file_path)
            
            return {
                'filename': filename,
                'file_size': stat.st_size,
                'mime_type': mimetypes.guess_type(filename)[0],
                'created_at': stat.st_ctime,
                'modified_at': stat.st_mtime
            }
        except Exception:
            return None
    
    def copy_file(self, source_path: str, destination_path: str) -> bool:
        """Copy file to new location"""
        try:
            shutil.copy2(source_path, destination_path)
            return True
        except Exception:
            return False
    
    def move_file(self, source_path: str, destination_path: str) -> bool:
        """Move file to new location"""
        try:
            shutil.move(source_path, destination_path)
            return True
        except Exception:
            return False
    
    def get_storage_usage(self) -> Dict:
        """Get storage usage statistics"""
        total_size = 0
        file_counts = {}
        
        for category in self.FILE_CATEGORIES.keys():
            category_path = os.path.join(self.upload_folder, category)
            if os.path.exists(category_path):
                category_size = 0
                category_count = 0
                
                for filename in os.listdir(category_path):
                    file_path = os.path.join(category_path, filename)
                    if os.path.isfile(file_path):
                        category_size += os.path.getsize(file_path)
                        category_count += 1
                
                total_size += category_size
                file_counts[category] = {
                    'count': category_count,
                    'size': category_size
                }
        
        return {
            'total_size': total_size,
            'total_files': sum(counts['count'] for counts in file_counts.values()),
            'categories': file_counts
        }
    
    def cleanup_orphaned_files(self, valid_file_paths: List[str]) -> int:
        """Clean up orphaned files not in the valid list"""
        cleaned_count = 0
        
        for category in self.FILE_CATEGORIES.keys():
            category_path = os.path.join(self.upload_folder, category)
            if os.path.exists(category_path):
                for filename in os.listdir(category_path):
                    file_path = os.path.join(category_path, filename)
                    if os.path.isfile(file_path) and file_path not in valid_file_paths:
                        if self.delete_file(file_path):
                            cleaned_count += 1
        
        return cleaned_count

# Global instance
file_upload_manager = FileUploadManager()
