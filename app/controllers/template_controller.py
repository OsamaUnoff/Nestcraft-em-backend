"""
Template Controller
Handles email template management
"""

from flask import request, jsonify
from flask_login import login_required, current_user
from app.models import EmailTemplate
from app.database import db

class TemplateController:
    """Template controller for email template management"""
    
    @staticmethod
    @login_required
    def get_templates():
        """Get all templates for current user"""
        try:
            page = request.args.get('page', 1, type=int)
            per_page = request.args.get('per_page', 10, type=int)
            
            templates = EmailTemplate.query.filter_by(user_id=current_user.id)\
                .order_by(EmailTemplate.created_at.desc())\
                .paginate(page=page, per_page=per_page, error_out=False)
            
            return jsonify({
                'templates': [{
                    'id': template.id,
                    'name': template.name,
                    'subject': template.subject,
                    'description': template.description,
                    'is_active': template.is_active,
                    'created_at': template.created_at.isoformat(),
                    'updated_at': template.updated_at.isoformat()
                } for template in templates.items],
                'pagination': {
                    'page': templates.page,
                    'pages': templates.pages,
                    'per_page': templates.per_page,
                    'total': templates.total,
                    'has_next': templates.has_next,
                    'has_prev': templates.has_prev
                }
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get templates: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def create_template():
        """Create new email template"""
        try:
            data = request.get_json()
            
            # Validate required fields
            required_fields = ['name', 'subject', 'body']
            if not data or not all(k in data for k in required_fields):
                return jsonify({'error': 'Missing required fields: name, subject, body'}), 400
            
            # Check if template name already exists for user
            existing = EmailTemplate.query.filter_by(
                user_id=current_user.id,
                name=data['name']
            ).first()
            
            if existing:
                return jsonify({'error': 'Template name already exists'}), 409
            
            # Create new template
            template = EmailTemplate(
                user_id=current_user.id,
                name=data['name'],
                subject=data['subject'],
                body=data['body'],
                html_body=data.get('html_body'),
                description=data.get('description', ''),
                is_active=data.get('is_active', True)
            )
            
            db.session.add(template)
            db.session.commit()
            
            return jsonify({
                'message': 'Template created successfully',
                'template': {
                    'id': template.id,
                    'name': template.name,
                    'subject': template.subject,
                    'description': template.description,
                    'is_active': template.is_active,
                    'created_at': template.created_at.isoformat()
                }
            }), 201
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to create template: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def get_template(template_id):
        """Get specific template"""
        try:
            template = EmailTemplate.query.filter_by(
                id=template_id,
                user_id=current_user.id
            ).first()
            
            if not template:
                return jsonify({'error': 'Template not found'}), 404
            
            return jsonify({
                'template': {
                    'id': template.id,
                    'name': template.name,
                    'subject': template.subject,
                    'body': template.body,
                    'html_body': template.html_body,
                    'description': template.description,
                    'is_active': template.is_active,
                    'created_at': template.created_at.isoformat(),
                    'updated_at': template.updated_at.isoformat()
                }
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get template: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def update_template(template_id):
        """Update email template"""
        try:
            template = EmailTemplate.query.filter_by(
                id=template_id,
                user_id=current_user.id
            ).first()
            
            if not template:
                return jsonify({'error': 'Template not found'}), 404
            
            data = request.get_json()
            if not data:
                return jsonify({'error': 'No data provided'}), 400
            
            # Update fields
            if 'name' in data:
                # Check if new name already exists
                existing = EmailTemplate.query.filter_by(
                    user_id=current_user.id,
                    name=data['name']
                ).filter(EmailTemplate.id != template_id).first()
                
                if existing:
                    return jsonify({'error': 'Template name already exists'}), 409
                
                template.name = data['name']
            
            if 'subject' in data:
                template.subject = data['subject']
            
            if 'body' in data:
                template.body = data['body']
            
            if 'html_body' in data:
                template.html_body = data['html_body']
            
            if 'description' in data:
                template.description = data['description']
            
            if 'is_active' in data:
                template.is_active = data['is_active']
            
            db.session.commit()
            
            return jsonify({
                'message': 'Template updated successfully',
                'template': {
                    'id': template.id,
                    'name': template.name,
                    'subject': template.subject,
                    'description': template.description,
                    'is_active': template.is_active,
                    'updated_at': template.updated_at.isoformat()
                }
            }), 200
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to update template: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def delete_template(template_id):
        """Delete email template"""
        try:
            template = EmailTemplate.query.filter_by(
                id=template_id,
                user_id=current_user.id
            ).first()
            
            if not template:
                return jsonify({'error': 'Template not found'}), 404
            
            db.session.delete(template)
            db.session.commit()
            
            return jsonify({'message': 'Template deleted successfully'}), 200
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to delete template: {str(e)}'}), 500
    
    @staticmethod
    @login_required
    def duplicate_template(template_id):
        """Duplicate email template"""
        try:
            template = EmailTemplate.query.filter_by(
                id=template_id,
                user_id=current_user.id
            ).first()
            
            if not template:
                return jsonify({'error': 'Template not found'}), 404
            
            # Create duplicate with modified name
            duplicate_name = f"{template.name} (Copy)"
            counter = 1
            
            # Ensure unique name
            while EmailTemplate.query.filter_by(
                user_id=current_user.id,
                name=duplicate_name
            ).first():
                counter += 1
                duplicate_name = f"{template.name} (Copy {counter})"
            
            # Create duplicate
            duplicate = EmailTemplate(
                user_id=current_user.id,
                name=duplicate_name,
                subject=template.subject,
                body=template.body,
                html_body=template.html_body,
                description=f"Copy of {template.description}" if template.description else "Duplicated template",
                is_active=True
            )
            
            db.session.add(duplicate)
            db.session.commit()
            
            return jsonify({
                'message': 'Template duplicated successfully',
                'template': {
                    'id': duplicate.id,
                    'name': duplicate.name,
                    'subject': duplicate.subject,
                    'description': duplicate.description,
                    'is_active': duplicate.is_active,
                    'created_at': duplicate.created_at.isoformat()
                }
            }), 201
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Failed to duplicate template: {str(e)}'}), 500
    
    @staticmethod
    def get_default_templates():
        """Get default/system templates"""
        try:
            default_templates = [
                {
                    'name': 'Welcome Email',
                    'subject': 'Welcome to {{company_name}}!',
                    'body': 'Hi {{name}},\n\nWelcome to our platform! We\'re excited to have you on board.\n\nBest regards,\nThe Team',
                    'html_body': '<h2>Welcome to {{company_name}}!</h2><p>Hi {{name}},</p><p>Welcome to our platform! We\'re excited to have you on board.</p><p>Best regards,<br>The Team</p>',
                    'description': 'A warm welcome email for new users'
                },
                {
                    'name': 'Newsletter Template',
                    'subject': '{{newsletter_title}} - {{date}}',
                    'body': 'Hello {{name}},\n\nHere\'s what\'s new this week:\n\n{{content}}\n\nThanks for reading!\nThe Team',
                    'html_body': '<h2>{{newsletter_title}}</h2><p>Hello {{name}},</p><p>Here\'s what\'s new this week:</p><div>{{content}}</div><p>Thanks for reading!<br>The Team</p>',
                    'description': 'A newsletter template with customizable content'
                },
                {
                    'name': 'Promotional Email',
                    'subject': 'Special Offer: {{offer_title}}',
                    'body': 'Hi {{name}},\n\nDon\'t miss out on our special offer!\n\n{{offer_details}}\n\nUse code: {{promo_code}}\n\nShop now!',
                    'html_body': '<h2>Special Offer: {{offer_title}}</h2><p>Hi {{name}},</p><p>Don\'t miss out on our special offer!</p><div>{{offer_details}}</div><p><strong>Use code: {{promo_code}}</strong></p><p><a href="{{shop_url}}">Shop now!</a></p>',
                    'description': 'A promotional email template for marketing campaigns'
                }
            ]
            
            return jsonify({'templates': default_templates}), 200
            
        except Exception as e:
            return jsonify({'error': f'Failed to get default templates: {str(e)}'}), 500
