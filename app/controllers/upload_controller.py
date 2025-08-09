"""
Upload Controller
Handles file uploads for recipient lists
"""

from flask import request, jsonify
from flask_login import login_required, current_user
from app.models import RecipientList, Recipient
from app.database import db
from app.services.upload_service import UploadService
from werkzeug.utils import secure_filename
import os

class UploadController:
    """Upload controller for file upload operations"""
    
    @staticmethod
    @login_required
    def upload_recipients():
        """Upload recipients from CSV/Excel file"""
        try:
            # Check if file is present
            if 'file' not in request.files:
                return jsonify({'error': 'No file provided'}), 400
            
            file = request.files['file']
            if file.filename == '':
                return jsonify({'error': 'No file selected'}), 400
            
            # Get form data
            list_id = request.form.get('list_id')
            list_name = request.form.get('list_name')
            
            # Validate that either list_id or list_name is provided
            if not list_id and not list_name:
                return jsonify({'error': 'Either list_id or list_name must be provided'}), 400
            
            # Get or create recipient list
            if list_id:
                recipient_list = RecipientList.query.filter_by(
                    id=list_id,
                    user_id=current_user.id
                ).first()
                
                if not recipient_list:
                    return jsonify({'error': 'Recipient list not found'}), 404
            else:
                # Create new list
                existing = RecipientList.query.filter_by(
                    user_id=current_user.id,
                    name=list_name
                ).first()
                
                if existing:
                    return jsonify({'error': 'List name already exists'}), 409
                
                recipient_list = RecipientList(
                    user_id=current_user.id,
                    name=list_name,
                    description=request.form.get('description', ''),
                    recipient_count=0
                )
                db.session.add(recipient_list)
                db.session.commit()
            
            # Process file upload
            upload_service = UploadService()
            result = upload_service.process_file(file, recipient_list.id)
            
            if result['success']:
                # Update recipient list count
                recipient_list.recipient_count = Recipient.query.filter_by(
                    recipient_list_id=recipient_list.id
                ).count()
                db.session.commit()
                
                return jsonify({
                    'message': 'File uploaded successfully',
                    'list_id': recipient_list.id,
                    'list_name': recipient_list.name,
                    'total_processed': result['total_processed'],
                    'successful': result['successful'],
                    'failed': result['failed'],
                    'duplicates': result['duplicates'],
                    'errors': result['errors']
                }), 200
            else:
                return jsonify({
                    'error': 'File processing failed',
                    'details': result['error']
                }), 400
                
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Upload failed: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def get_upload_template():
        """Get CSV template for recipient upload"""
        try:
            from flask import make_response
            import io
            import csv
            
            # Create CSV template
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Write header
            writer.writerow(['email', 'name', 'company', 'phone', 'custom_field_1', 'custom_field_2'])
            
            # Write sample data
            writer.writerow([
                'john.doe@example.com',
                'John Doe',
                'Example Corp',
                '+1234567890',
                'Sample Value 1',
                'Sample Value 2'
            ])
            writer.writerow([
                'jane.smith@example.com',
                'Jane Smith',
                'Another Corp',
                '+0987654321',
                'Sample Value 3',
                'Sample Value 4'
            ])
            
            # Create response
            response = make_response(output.getvalue())
            response.headers['Content-Type'] = 'text/csv'
            response.headers['Content-Disposition'] = 'attachment; filename=recipient_template.csv'
            
            return response
            
        except Exception as e:
            return jsonify({'error': f'Failed to generate template: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def validate_file():
        """Validate uploaded file before processing"""
        try:
            if 'file' not in request.files:
                return jsonify({'error': 'No file provided'}), 400
            
            file = request.files['file']
            if file.filename == '':
                return jsonify({'error': 'No file selected'}), 400
            
            # Validate file
            upload_service = UploadService()
            validation_result = upload_service.validate_file(file)
            
            if validation_result['valid']:
                return jsonify({
                    'valid': True,
                    'file_info': {
                        'filename': validation_result['filename'],
                        'file_type': validation_result['file_type'],
                        'estimated_rows': validation_result['estimated_rows'],
                        'columns': validation_result['columns']
                    }
                }), 200
            else:
                return jsonify({
                    'valid': False,
                    'errors': validation_result['errors']
                }), 400
                
        except Exception as e:
            return jsonify({'error': f'File validation failed: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def get_upload_history():
        """Get upload history for current user"""
        try:
            # This would require an UploadHistory model to track uploads
            # For now, return recent recipient lists as upload history
            recent_lists = RecipientList.query.filter_by(user_id=current_user.id)\
                .order_by(RecipientList.created_at.desc()).limit(10).all()
            
            history = []
            for list_item in recent_lists:
                history.append({
                    'id': list_item.id,
                    'list_name': list_item.name,
                    'recipient_count': list_item.recipient_count,
                    'created_at': list_item.created_at.isoformat(),
                    'status': 'completed'  # Assuming all are completed
                })
            
            return jsonify({'history': history}), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get upload history: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def export_recipients(list_id):
        """Export recipients from a list to CSV"""
        try:
            recipient_list = RecipientList.query.filter_by(
                id=list_id,
                user_id=current_user.id
            ).first()
            
            if not recipient_list:
                return jsonify({'error': 'Recipient list not found'}), 404
            
            recipients = Recipient.query.filter_by(recipient_list_id=list_id).all()
            
            if not recipients:
                return jsonify({'error': 'No recipients found in this list'}), 404
            
            from flask import make_response
            import io
            import csv
            
            # Create CSV export
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Write header
            headers = ['email', 'name']
            
            # Get all custom field keys
            custom_fields = set()
            for recipient in recipients:
                if recipient.custom_fields:
                    custom_fields.update(recipient.custom_fields.keys())
            
            headers.extend(sorted(custom_fields))
            writer.writerow(headers)
            
            # Write recipient data
            for recipient in recipients:
                row = [recipient.email, recipient.name or '']
                
                # Add custom fields
                for field in sorted(custom_fields):
                    value = ''
                    if recipient.custom_fields and field in recipient.custom_fields:
                        value = recipient.custom_fields[field]
                    row.append(value)
                
                writer.writerow(row)
            
            # Create response
            response = make_response(output.getvalue())
            response.headers['Content-Type'] = 'text/csv'
            response.headers['Content-Disposition'] = f'attachment; filename={recipient_list.name}_recipients.csv'
            
            return response
            
        except Exception as e:
            return jsonify({'error': f'Export failed: {str(e)}'}), 500
    
    @staticmethod
    def get_supported_formats():
        """Get list of supported file formats"""
        try:
            formats = [
                {
                    'extension': '.csv',
                    'mime_type': 'text/csv',
                    'description': 'Comma Separated Values',
                    'max_size': '10MB'
                },
                {
                    'extension': '.xlsx',
                    'mime_type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                    'description': 'Excel Spreadsheet',
                    'max_size': '10MB'
                },
                {
                    'extension': '.xls',
                    'mime_type': 'application/vnd.ms-excel',
                    'description': 'Excel 97-2003 Workbook',
                    'max_size': '10MB'
                }
            ]
            
            return jsonify({
                'supported_formats': formats,
                'requirements': {
                    'required_columns': ['email'],
                    'optional_columns': ['name', 'company', 'phone'],
                    'custom_fields': 'Any additional columns will be treated as custom fields',
                    'max_file_size': '10MB',
                    'max_recipients': 10000
                }
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get supported formats: {str(e)}'}), 500
