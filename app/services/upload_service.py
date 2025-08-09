"""
Upload Service
Handles file upload processing for recipients
"""

import csv
import io
import pandas as pd
from app.models import Recipient
from app.database import db
from app.utils.validators import validate_email

class UploadService:
    """Service for processing file uploads"""
    
    def process_upload(self, file, recipient_list, form_data):
        """
        Process uploaded file and add recipients to the list
        
        Args:
            file: Uploaded file object
            recipient_list: RecipientList instance
            form_data: Form data from request
            
        Returns:
            dict: Result with success status and counts
        """
        try:
            imported = 0
            skipped = 0
            
            # Get file format
            file_format = form_data.get('file_format', 'csv')
            
            # Check if list is empty for optimization
            list_is_empty = recipient_list.total_recipients == 0
            existing_emails = set()
            
            # If list is not empty, get existing emails for duplicate checking
            if not list_is_empty:
                existing_recipients = Recipient.query.filter_by(list_id=recipient_list.id).all()
                existing_emails = {r.email.lower() for r in existing_recipients}
            
            if file_format == 'txt':
                result = self._process_text_file(file, recipient_list, existing_emails, list_is_empty)
            elif file_format == 'csv':
                result = self._process_csv_file(file, recipient_list, existing_emails, list_is_empty, form_data)
            elif file_format == 'excel':
                result = self._process_excel_file(file, recipient_list, existing_emails, list_is_empty, form_data)
            else:
                return {'success': False, 'error': 'Unsupported file format'}
            
            # Commit changes and update counts
            db.session.commit()
            recipient_list.update_counts()
            
            return {
                'success': True,
                'imported': result['imported'],
                'skipped': result['skipped']
            }
            
        except Exception as e:
            db.session.rollback()
            return {
                'success': False,
                'error': str(e)
            }
    
    def _process_text_file(self, file, recipient_list, existing_emails, list_is_empty):
        """Process text file (one email per line)"""
        imported = 0
        skipped = 0
        
        content = file.read().decode('utf-8')
        emails = [line.strip() for line in content.split('\n') if line.strip()]
        
        for email in emails:
            if validate_email(email):
                email_lower = email.lower()
                
                # Check for duplicates
                is_duplicate = email_lower in existing_emails
                
                if not is_duplicate:
                    recipient = Recipient(
                        list_id=recipient_list.id,
                        email=email
                    )
                    db.session.add(recipient)
                    imported += 1
                    existing_emails.add(email_lower)
                else:
                    skipped += 1
            else:
                skipped += 1
        
        return {'imported': imported, 'skipped': skipped}
    
    def _process_csv_file(self, file, recipient_list, existing_emails, list_is_empty, form_data):
        """Process CSV file"""
        imported = 0
        skipped = 0
        
        content = file.read().decode('utf-8')
        csv_reader = csv.DictReader(io.StringIO(content))
        
        # Get column mappings
        email_column = form_data.get('email_column', 'email')
        first_name_column = form_data.get('first_name_column', 'first_name')
        last_name_column = form_data.get('last_name_column', 'last_name')
        company_column = form_data.get('company_column', 'company')
        phone_column = form_data.get('phone_column', 'phone')
        
        # Get field selections
        include_first_name = form_data.get('include_first_name', 'false').lower() == 'true'
        include_last_name = form_data.get('include_last_name', 'false').lower() == 'true'
        include_company = form_data.get('include_company', 'false').lower() == 'true'
        include_phone = form_data.get('include_phone', 'false').lower() == 'true'
        
        for row in csv_reader:
            email = row.get(email_column, '').strip()
            
            if email and validate_email(email):
                email_lower = email.lower()
                
                # Check for duplicates
                is_duplicate = email_lower in existing_emails
                
                if not is_duplicate:
                    # Build recipient data
                    recipient_data = {
                        'list_id': recipient_list.id,
                        'email': email
                    }
                    
                    if include_first_name:
                        recipient_data['first_name'] = row.get(first_name_column, '').strip()
                    
                    if include_last_name:
                        recipient_data['last_name'] = row.get(last_name_column, '').strip()
                    
                    if include_company:
                        recipient_data['company'] = row.get(company_column, '').strip()
                    
                    if include_phone:
                        recipient_data['phone'] = row.get(phone_column, '').strip()
                    
                    recipient = Recipient(**recipient_data)
                    db.session.add(recipient)
                    imported += 1
                    existing_emails.add(email_lower)
                else:
                    skipped += 1
            else:
                skipped += 1
        
        return {'imported': imported, 'skipped': skipped}
    
    def _process_excel_file(self, file, recipient_list, existing_emails, list_is_empty, form_data):
        """Process Excel file"""
        imported = 0
        skipped = 0
        
        try:
            df = pd.read_excel(file)
        except Exception as e:
            return {'imported': 0, 'skipped': 0, 'error': f'Error reading Excel file: {str(e)}'}
        
        # Get column mappings
        email_column = form_data.get('email_column', 'email')
        first_name_column = form_data.get('first_name_column', 'first_name')
        last_name_column = form_data.get('last_name_column', 'last_name')
        company_column = form_data.get('company_column', 'company')
        phone_column = form_data.get('phone_column', 'phone')
        
        # Get field selections
        include_first_name = form_data.get('include_first_name', 'false').lower() == 'true'
        include_last_name = form_data.get('include_last_name', 'false').lower() == 'true'
        include_company = form_data.get('include_company', 'false').lower() == 'true'
        include_phone = form_data.get('include_phone', 'false').lower() == 'true'
        
        for _, row in df.iterrows():
            email = str(row.get(email_column, '')).strip()
            
            if email and validate_email(email):
                email_lower = email.lower()
                
                # Check for duplicates
                is_duplicate = email_lower in existing_emails
                
                if not is_duplicate:
                    # Build recipient data
                    recipient_data = {
                        'list_id': recipient_list.id,
                        'email': email
                    }
                    
                    if include_first_name:
                        recipient_data['first_name'] = str(row.get(first_name_column, '')).strip()
                    
                    if include_last_name:
                        recipient_data['last_name'] = str(row.get(last_name_column, '')).strip()
                    
                    if include_company:
                        recipient_data['company'] = str(row.get(company_column, '')).strip()
                    
                    if include_phone:
                        recipient_data['phone'] = str(row.get(phone_column, '')).strip()
                    
                    recipient = Recipient(**recipient_data)
                    db.session.add(recipient)
                    imported += 1
                    existing_emails.add(email_lower)
                else:
                    skipped += 1
            else:
                skipped += 1
        
        return {'imported': imported, 'skipped': skipped} 