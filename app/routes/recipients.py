"""
Recipients API Routes
Complete CRUD operations for recipient lists and recipients with CSV/XLS upload
"""

from flask import Blueprint, request, jsonify
from app.models.recipient import RecipientList, Recipient
from app.database import db
from app.utils.decorators import handle_errors, require_json
from app.utils.jwt_utils import jwt_required, get_current_user
from sqlalchemy import desc, or_, and_
from datetime import datetime, timezone
import pandas as pd
import io
import os
import uuid
from werkzeug.utils import secure_filename

recipients_bp = Blueprint('recipients', __name__)

@recipients_bp.route('/lists', methods=['GET'])
@jwt_required
@handle_errors
def get_recipient_lists():
    """Get all recipient lists for the current user with search and filtering"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        # Get query parameters
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        search = request.args.get('search', '', type=str)

        # Build query
        query = RecipientList.query.filter_by(user_id=current_user.id)

        # Add search filter
        if search:
            query = query.filter(
                or_(
                    RecipientList.name.ilike(f'%{search}%'),
                    RecipientList.description.ilike(f'%{search}%')
                )
            )

        # Execute query with pagination
        lists = query.order_by(desc(RecipientList.created_at))\
            .paginate(page=page, per_page=per_page, error_out=False)

        result = []
        for lst in lists.items:
            # Update counts before returning
            lst.update_counts()
            db.session.commit()

            result.append({
                'id': lst.id,
                'name': lst.name,
                'description': lst.description,
                'total_recipients': lst.total_recipients,
                'active_recipients': lst.active_recipients,
                'csv_filename': lst.csv_filename,
                'csv_upload_date': lst.csv_upload_date.isoformat() if lst.csv_upload_date else None,
                'csv_rows_processed': lst.csv_rows_processed,
                'csv_rows_failed': lst.csv_rows_failed,
                'created_at': lst.created_at.isoformat() if lst.created_at else None,
                'updated_at': lst.updated_at.isoformat() if lst.updated_at else None
            })

        return jsonify({
            'success': True,
            'data': result,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': lists.total,
                'pages': lists.pages,
                'has_next': lists.has_next,
                'has_prev': lists.has_prev
            }
        }), 200

    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to fetch recipient lists: {str(e)}'
        }), 500

@recipients_bp.route('/lists', methods=['POST'])
@jwt_required
@require_json
@handle_errors
def create_recipient_list():
    """Create a new recipient list"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        data = request.get_json()

        if not data or 'name' not in data:
            return jsonify({'success': False, 'error': 'Name is required'}), 400

        # Check if list name already exists for this user
        existing_list = RecipientList.query.filter_by(
            user_id=current_user.id,
            name=data['name']
        ).first()
        
        if existing_list:
            return jsonify({'success': False, 'error': 'List name already exists'}), 400
        
        new_list = RecipientList(
            user_id=current_user.id,
            name=data['name'],
            description=data.get('description', '')
        )
        
        db.session.add(new_list)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'data': {
                'id': new_list.id,
                'name': new_list.name,
                'description': new_list.description,
                'recipient_count': 0,
                'created_at': new_list.created_at.isoformat() if new_list.created_at else None
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@recipients_bp.route('/lists/<int:list_id>', methods=['GET'])
@jwt_required
@handle_errors
def get_recipient_list(list_id):
    """Get a specific recipient list with detailed information"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        recipient_list = RecipientList.query.filter_by(
            id=list_id,
            user_id=current_user.id
        ).first()

        if not recipient_list:
            return jsonify({'success': False, 'error': 'Recipient list not found'}), 404

        # Update counts
        recipient_list.update_counts()
        db.session.commit()

        return jsonify({
            'success': True,
            'data': {
                'id': recipient_list.id,
                'name': recipient_list.name,
                'description': recipient_list.description,
                'total_recipients': recipient_list.total_recipients,
                'active_recipients': recipient_list.active_recipients,
                'csv_filename': recipient_list.csv_filename,
                'csv_upload_date': recipient_list.csv_upload_date.isoformat() if recipient_list.csv_upload_date else None,
                'csv_rows_processed': recipient_list.csv_rows_processed,
                'csv_rows_failed': recipient_list.csv_rows_failed,
                'created_at': recipient_list.created_at.isoformat() if recipient_list.created_at else None,
                'updated_at': recipient_list.updated_at.isoformat() if recipient_list.updated_at else None
            }
        }), 200

    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to get recipient list: {str(e)}'
        }), 500

@recipients_bp.route('/lists/<int:list_id>', methods=['DELETE'])
@jwt_required
@handle_errors
def delete_recipient_list(list_id):
    """Delete a recipient list and all its recipients"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        recipient_list = RecipientList.query.filter_by(
            id=list_id,
            user_id=current_user.id
        ).first()

        if not recipient_list:
            return jsonify({'success': False, 'error': 'Recipient list not found'}), 404

        # Check if list is being used by any campaigns
        # Note: This would need to be implemented based on your campaign model
        # For now, we'll allow deletion

        db.session.delete(recipient_list)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Recipient list deleted successfully'
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'Failed to delete recipient list: {str(e)}'
        }), 500

@recipients_bp.route('/lists/<int:list_id>/recipients', methods=['GET'])
@jwt_required
@handle_errors
def get_recipients(list_id):
    """Get recipients in a specific list with search and filtering"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        # Verify list ownership
        recipient_list = RecipientList.query.filter_by(
            id=list_id,
            user_id=current_user.id
        ).first()

        if not recipient_list:
            return jsonify({'success': False, 'error': 'Recipient list not found'}), 404

        # Get query parameters
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        search = request.args.get('search', '', type=str)
        active_only = request.args.get('active_only', False, type=bool)

        # Build query
        query = Recipient.query.filter_by(list_id=list_id)

        # Add search filter
        if search:
            query = query.filter(
                or_(
                    Recipient.email.ilike(f'%{search}%'),
                    Recipient.first_name.ilike(f'%{search}%'),
                    Recipient.last_name.ilike(f'%{search}%'),
                    Recipient.company.ilike(f'%{search}%')
                )
            )

        # Add active filter
        if active_only:
            query = query.filter(Recipient.is_active == True)

        # Execute query with pagination
        recipients = query.order_by(desc(Recipient.created_at))\
            .paginate(page=page, per_page=per_page, error_out=False)

        result = []
        for recipient in recipients.items:
            result.append(recipient.to_dict())

        return jsonify({
            'success': True,
            'data': result,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': recipients.total,
                'pages': recipients.pages,
                'has_next': recipients.has_next,
                'has_prev': recipients.has_prev
            }
        }), 200

    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to get recipients: {str(e)}'
        }), 500

# ============================================================================
# RECIPIENT LIST CRUD OPERATIONS
# ============================================================================

@recipients_bp.route('/lists/<int:list_id>', methods=['PUT'])
@jwt_required
@require_json
@handle_errors
def update_recipient_list(list_id):
    """Update a recipient list"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        data = request.get_json()

        # Find the list
        recipient_list = RecipientList.query.filter_by(
            id=list_id,
            user_id=current_user.id
        ).first()

        if not recipient_list:
            return jsonify({
                'success': False,
                'error': 'Recipient list not found'
            }), 404

        # Update fields
        if 'name' in data:
            # Check for duplicate names (excluding current list)
            existing_list = RecipientList.query.filter(
                and_(
                    RecipientList.user_id == current_user.id,
                    RecipientList.name == data['name'],
                    RecipientList.id != list_id
                )
            ).first()

            if existing_list:
                return jsonify({
                    'success': False,
                    'error': 'A recipient list with this name already exists'
                }), 400

            recipient_list.name = data['name']

        if 'description' in data:
            recipient_list.description = data['description']

        recipient_list.updated_at = datetime.now(timezone.utc)
        db.session.commit()

        return jsonify({
            'success': True,
            'data': {
                'id': recipient_list.id,
                'name': recipient_list.name,
                'description': recipient_list.description,
                'total_recipients': recipient_list.total_recipients,
                'active_recipients': recipient_list.active_recipients,
                'updated_at': recipient_list.updated_at.isoformat()
            },
            'message': 'Recipient list updated successfully'
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'Failed to update recipient list: {str(e)}'
        }), 500

# ============================================================================
# CSV/XLS UPLOAD FUNCTIONALITY
# ============================================================================

@recipients_bp.route('/lists/<int:list_id>/upload', methods=['POST'])
@jwt_required
@handle_errors
def upload_recipients_file(list_id):
    """Upload recipients from CSV or XLS file"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        # Find the list
        recipient_list = RecipientList.query.filter_by(
            id=list_id,
            user_id=current_user.id
        ).first()

        if not recipient_list:
            return jsonify({
                'success': False,
                'error': 'Recipient list not found'
            }), 404

        # Check if file was uploaded
        if 'file' not in request.files:
            return jsonify({
                'success': False,
                'error': 'No file uploaded'
            }), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({
                'success': False,
                'error': 'No file selected'
            }), 400

        # Validate file type
        allowed_extensions = {'.csv', '.xlsx', '.xls'}
        file_ext = os.path.splitext(file.filename)[1].lower()

        if file_ext not in allowed_extensions:
            return jsonify({
                'success': False,
                'error': 'Invalid file type. Only CSV, XLS, and XLSX files are allowed'
            }), 400

        # Process the file
        try:
            # Read file content
            file_content = file.read()

            # Parse based on file type
            if file_ext == '.csv':
                df = pd.read_csv(io.BytesIO(file_content))
            else:  # .xlsx or .xls
                df = pd.read_excel(io.BytesIO(file_content))

            # Validate required columns
            required_columns = ['email']
            optional_columns = ['first_name', 'last_name', 'company', 'phone']

            if 'email' not in df.columns:
                return jsonify({
                    'success': False,
                    'error': 'Email column is required in the file'
                }), 400

            # Process recipients
            processed_count = 0
            failed_count = 0
            errors = []

            for index, row in df.iterrows():
                try:
                    email = str(row['email']).strip().lower()

                    # Basic email validation
                    if not email or '@' not in email:
                        failed_count += 1
                        errors.append(f'Row {index + 2}: Invalid email format')
                        continue

                    # Check if recipient already exists in this list
                    existing_recipient = Recipient.query.filter_by(
                        list_id=list_id,
                        email=email
                    ).first()

                    if existing_recipient:
                        # Update existing recipient
                        if 'first_name' in df.columns and pd.notna(row.get('first_name')):
                            existing_recipient.first_name = str(row['first_name']).strip()
                        if 'last_name' in df.columns and pd.notna(row.get('last_name')):
                            existing_recipient.last_name = str(row['last_name']).strip()
                        if 'company' in df.columns and pd.notna(row.get('company')):
                            existing_recipient.company = str(row['company']).strip()
                        if 'phone' in df.columns and pd.notna(row.get('phone')):
                            existing_recipient.phone = str(row['phone']).strip()

                        existing_recipient.updated_at = datetime.now(timezone.utc)
                    else:
                        # Create new recipient
                        recipient = Recipient(
                            list_id=list_id,
                            email=email,
                            first_name=str(row.get('first_name', '')).strip() if pd.notna(row.get('first_name')) else None,
                            last_name=str(row.get('last_name', '')).strip() if pd.notna(row.get('last_name')) else None,
                            company=str(row.get('company', '')).strip() if pd.notna(row.get('company')) else None,
                            phone=str(row.get('phone', '')).strip() if pd.notna(row.get('phone')) else None,
                            is_active=True
                        )
                        db.session.add(recipient)

                    processed_count += 1

                except Exception as row_error:
                    failed_count += 1
                    errors.append(f'Row {index + 2}: {str(row_error)}')
                    continue

            # Update list metadata
            recipient_list.csv_filename = secure_filename(file.filename)
            recipient_list.csv_upload_date = datetime.now(timezone.utc)
            recipient_list.csv_rows_processed = processed_count
            recipient_list.csv_rows_failed = failed_count
            recipient_list.update_counts()

            db.session.commit()

            return jsonify({
                'success': True,
                'data': {
                    'list_id': list_id,
                    'filename': recipient_list.csv_filename,
                    'total_rows': len(df),
                    'processed_count': processed_count,
                    'failed_count': failed_count,
                    'total_recipients': recipient_list.total_recipients,
                    'active_recipients': recipient_list.active_recipients,
                    'errors': errors[:10] if errors else []  # Limit to first 10 errors
                },
                'message': f'File uploaded successfully. {processed_count} recipients processed, {failed_count} failed.'
            }), 200

        except Exception as parse_error:
            return jsonify({
                'success': False,
                'error': f'Failed to parse file: {str(parse_error)}'
            }), 400

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'Failed to upload file: {str(e)}'
        }), 500

# ============================================================================
# INDIVIDUAL RECIPIENT CRUD OPERATIONS
# ============================================================================

@recipients_bp.route('/lists/<int:list_id>/recipients', methods=['POST'])
@jwt_required
@require_json
@handle_errors
def create_recipient(list_id):
    """Add a single recipient to a list"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        # Verify list ownership
        recipient_list = RecipientList.query.filter_by(
            id=list_id,
            user_id=current_user.id
        ).first()

        if not recipient_list:
            return jsonify({
                'success': False,
                'error': 'Recipient list not found'
            }), 404

        data = request.get_json()

        # Validate required fields
        if not data or 'email' not in data:
            return jsonify({
                'success': False,
                'error': 'Email is required'
            }), 400

        email = data['email'].strip().lower()

        # Basic email validation
        if '@' not in email:
            return jsonify({
                'success': False,
                'error': 'Invalid email format'
            }), 400

        # Check if recipient already exists in this list
        existing_recipient = Recipient.query.filter_by(
            list_id=list_id,
            email=email
        ).first()

        if existing_recipient:
            return jsonify({
                'success': False,
                'error': 'Recipient already exists in this list'
            }), 400

        # Create new recipient
        recipient = Recipient(
            list_id=list_id,
            email=email,
            first_name=data.get('first_name', '').strip() if data.get('first_name') else None,
            last_name=data.get('last_name', '').strip() if data.get('last_name') else None,
            company=data.get('company', '').strip() if data.get('company') else None,
            phone=data.get('phone', '').strip() if data.get('phone') else None,
            is_active=data.get('is_active', True)
        )
        
        # Handle custom fields
        custom_fields = data.get('custom_fields', {})
        if custom_fields:
            recipient.set_custom_fields(custom_fields)

        db.session.add(recipient)

        # Update list counts
        recipient_list.update_counts()

        db.session.commit()

        return jsonify({
            'success': True,
            'data': recipient.to_dict(),
            'message': 'Recipient added successfully'
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'Failed to create recipient: {str(e)}'
        }), 500

@recipients_bp.route('/recipients/<int:recipient_id>', methods=['PUT'])
@jwt_required
@require_json
@handle_errors
def update_recipient(recipient_id):
    """Update a recipient"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        # Find recipient and verify ownership through list
        recipient = db.session.query(Recipient)\
            .join(RecipientList)\
            .filter(
                Recipient.id == recipient_id,
                RecipientList.user_id == current_user.id
            ).first()

        if not recipient:
            return jsonify({
                'success': False,
                'error': 'Recipient not found'
            }), 404

        data = request.get_json()

        # Update fields
        if 'email' in data:
            email = data['email'].strip().lower()
            if '@' not in email:
                return jsonify({
                    'success': False,
                    'error': 'Invalid email format'
                }), 400

            # Check for duplicate email in the same list
            existing_recipient = Recipient.query.filter(
                and_(
                    Recipient.list_id == recipient.list_id,
                    Recipient.email == email,
                    Recipient.id != recipient_id
                )
            ).first()

            if existing_recipient:
                return jsonify({
                    'success': False,
                    'error': 'Email already exists in this list'
                }), 400

            recipient.email = email

        if 'first_name' in data:
            recipient.first_name = data['first_name'].strip() if data['first_name'] else None
        if 'last_name' in data:
            recipient.last_name = data['last_name'].strip() if data['last_name'] else None
        if 'company' in data:
            recipient.company = data['company'].strip() if data['company'] else None
        if 'phone' in data:
            recipient.phone = data['phone'].strip() if data['phone'] else None
        if 'custom_fields' in data:
            recipient.custom_fields = data['custom_fields']
        if 'is_active' in data:
            recipient.is_active = data['is_active']

        recipient.updated_at = datetime.now(timezone.utc)

        # Update list counts
        recipient.recipient_list.update_counts()

        db.session.commit()

        return jsonify({
            'success': True,
            'data': recipient.to_dict(),
            'message': 'Recipient updated successfully'
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'Failed to update recipient: {str(e)}'
        }), 500

@recipients_bp.route('/recipients/<int:recipient_id>', methods=['DELETE'])
@jwt_required
@handle_errors
def delete_recipient(recipient_id):
    """Delete a recipient"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        # Find recipient and verify ownership through list
        recipient = db.session.query(Recipient)\
            .join(RecipientList)\
            .filter(
                Recipient.id == recipient_id,
                RecipientList.user_id == current_user.id
            ).first()

        if not recipient:
            return jsonify({
                'success': False,
                'error': 'Recipient not found'
            }), 404

        # Store list reference for count update
        recipient_list = recipient.recipient_list

        # Delete recipient
        db.session.delete(recipient)

        # Update list counts
        recipient_list.update_counts()

        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Recipient deleted successfully'
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'Failed to delete recipient: {str(e)}'
        }), 500

# ============================================================================
# UTILITY ENDPOINTS
# ============================================================================

@recipients_bp.route('/lists/<int:list_id>/export', methods=['GET'])
@jwt_required
@handle_errors
def export_recipients(list_id):
    """Export recipients to CSV"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        # Verify list ownership
        recipient_list = RecipientList.query.filter_by(
            id=list_id,
            user_id=current_user.id
        ).first()

        if not recipient_list:
            return jsonify({
                'success': False,
                'error': 'Recipient list not found'
            }), 404

        # Get all recipients
        recipients = Recipient.query.filter_by(list_id=list_id).all()

        # Convert to DataFrame
        data = []
        for recipient in recipients:
            row = {
                'email': recipient.email,
                'first_name': recipient.first_name or '',
                'last_name': recipient.last_name or '',
                'company': recipient.company or '',
                'phone': recipient.phone or '',
                'is_active': recipient.is_active,
                'created_at': recipient.created_at.isoformat() if recipient.created_at else ''
            }

            # Add custom fields
            if recipient.custom_fields:
                for key, value in recipient.custom_fields.items():
                    row[f'custom_{key}'] = value

            data.append(row)

        df = pd.DataFrame(data)

        # Convert to CSV
        csv_buffer = io.StringIO()
        df.to_csv(csv_buffer, index=False)
        csv_content = csv_buffer.getvalue()

        return jsonify({
            'success': True,
            'data': {
                'filename': f'{recipient_list.name}_recipients.csv',
                'content': csv_content,
                'total_recipients': len(recipients)
            }
        }), 200

    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to export recipients: {str(e)}'
        }), 500

@recipients_bp.route('/lists/<int:list_id>/stats', methods=['GET'])
@jwt_required
@handle_errors
def get_list_stats(list_id):
    """Get detailed statistics for a recipient list"""
    try:
        current_user = get_current_user()
        if not current_user:
            return jsonify({'success': False, 'error': 'Authentication required'}), 401

        # Verify list ownership
        recipient_list = RecipientList.query.filter_by(
            id=list_id,
            user_id=current_user.id
        ).first()

        if not recipient_list:
            return jsonify({
                'success': False,
                'error': 'Recipient list not found'
            }), 404

        # Update counts
        recipient_list.update_counts()
        db.session.commit()

        # Get additional stats
        recipients = Recipient.query.filter_by(list_id=list_id)

        stats = {
            'total_recipients': recipient_list.total_recipients,
            'active_recipients': recipient_list.active_recipients,
            'inactive_recipients': recipient_list.total_recipients - recipient_list.active_recipients,
            'csv_upload_info': {
                'filename': recipient_list.csv_filename,
                'upload_date': recipient_list.csv_upload_date.isoformat() if recipient_list.csv_upload_date else None,
                'rows_processed': recipient_list.csv_rows_processed,
                'rows_failed': recipient_list.csv_rows_failed
            },
            'recent_additions': recipients.order_by(desc(Recipient.created_at)).limit(5).count(),
            'has_custom_fields': recipients.filter(Recipient.custom_fields.isnot(None)).count() > 0
        }

        return jsonify({
            'success': True,
            'data': stats
        }), 200

    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to get list stats: {str(e)}'
        }), 500
