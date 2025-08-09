"""
NestCraft Email Marketing Platform
Main application factory and configuration
"""

import os
from pathlib import Path
from flask import Flask, send_from_directory, render_template_string, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_mail import Mail
from flask_cors import CORS

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Initialize extensions
from .database import db
login_manager = LoginManager()
csrf = CSRFProtect()
mail = Mail()

def register_swagger_routes(app):
    """Register Swagger documentation routes"""

    @app.route('/api/swagger.yaml')
    def api_swagger_yaml():
        """Serve the swagger.yaml file"""
        try:
            # Get the absolute path to the api directory
            import os
            api_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'api')
            response = send_from_directory(api_dir, 'swagger.yaml')
            response.headers['Content-Type'] = 'text/yaml'
            return response
        except Exception as e:
            return {'error': f'Swagger documentation not found: {str(e)}'}, 404

    @app.route('/docs')
    def docs():
        """Serve Swagger UI"""
        swagger_ui_html = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>NestCraft API Documentation</title>
            <link rel="stylesheet" type="text/css" href="https://unpkg.com/swagger-ui-dist@3.25.0/swagger-ui.css" />
            <style>
                html { box-sizing: border-box; overflow: -moz-scrollbars-vertical; overflow-y: scroll; }
                *, *:before, *:after { box-sizing: inherit; }
                body { margin:0; background: #fafafa; }
            </style>
        </head>
        <body>
            <div id="swagger-ui"></div>
            <script src="https://unpkg.com/swagger-ui-dist@3.25.0/swagger-ui-bundle.js"></script>
            <script src="https://unpkg.com/swagger-ui-dist@3.25.0/swagger-ui-standalone-preset.js"></script>
            <script>
                window.onload = function() {
                    const ui = SwaggerUIBundle({
                        url: '/api/swagger.yaml',
                        dom_id: '#swagger-ui',
                        deepLinking: true,
                        presets: [
                            SwaggerUIBundle.presets.apis,
                            SwaggerUIStandalonePreset
                        ],
                        plugins: [
                            SwaggerUIBundle.plugins.DownloadUrl
                        ],
                        layout: "StandaloneLayout"
                    });
                };
            </script>
        </body>
        </html>
        """
        return render_template_string(swagger_ui_html)

def create_app(config=None):
    """Application factory"""
    app = Flask(__name__)
    
    # Load configuration
    if config:
        app.config.from_object(config)
    else:
        app.config.from_object('app.config.Config')
    
    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    mail.init_app(app)
    CORS(app,
         supports_credentials=True,
         origins=['http://localhost:3000', 'http://127.0.0.1:3000', 'http://localhost:5173', 'http://127.0.0.1:5173', 'http://localhost:5174', 'http://127.0.0.1:5174'],
         allow_headers=['Content-Type', 'Authorization'],
         methods=['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'])
    
    # Configure login manager
    login_manager.login_view = None  # Disable automatic redirects for API
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'info'

    # Custom unauthorized handler for API routes
    @login_manager.unauthorized_handler
    def unauthorized():
        from flask import request, jsonify
        if request.path.startswith('/api/'):
            return jsonify({'error': 'Authentication required', 'success': False}), 401
        else:
            return redirect(url_for('auth.login'))
    
    # User loader for Flask-Login
    @login_manager.user_loader
    def load_user(user_id):
        from .models import User
        return User.query.get(int(user_id))
    
    # Register blueprints
    from .routes import init_app as init_routes
    init_routes(app)

    # Register Swagger documentation routes
    register_swagger_routes(app)
    
    # Register error handlers
    register_error_handlers(app)
    
    # Initialize database
    with app.app_context():
        # Force metadata refresh for SQLAlchemy
        db.metadata.clear()
        db.create_all()
        # Only create default data if not in initialization mode
        if not os.environ.get('SKIP_DEFAULT_DATA'):
            create_default_data()

    # Import models to ensure they are registered with SQLAlchemy
    from . import models

    return app

def register_error_handlers(app):
    """Register error handlers"""
    
    @app.errorhandler(404)
    def not_found_error(error):
        return {'success': False, 'error': 'Not found'}, 404
    
    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return {'success': False, 'error': 'Internal server error'}, 500
    
    @app.errorhandler(403)
    def forbidden_error(error):
        return {'success': False, 'error': 'Forbidden'}, 403
    
    @app.errorhandler(401)
    def unauthorized_error(error):
        return {'success': False, 'error': 'Unauthorized'}, 401

def create_default_data():
    """Create default data if needed"""
    from .models import User, Settings

    try:
        # Create default settings if they don't exist
        if not Settings.query.first():
            default_settings = Settings(
                daily_email_limit=1000,
                hourly_email_limit=100,
                max_contacts=10000,
                max_smtp_accounts=5,
                spam_check_enabled=True,
                spam_threshold=5.0,
                default_sender_name="NestCraft Mailer"
            )
            db.session.add(default_settings)
            db.session.commit()
    except Exception as e:
        # If tables don't exist yet, skip default data creation
        print(f"Skipping default data creation: {e}")
        db.session.rollback()
        print("✅ Default settings created")

    try:
        # Create admin user if no users exist
        if not User.query.first():
            admin_user = User(
                username='admin',
                email='admin@nestcraft.com',
                first_name='Admin',
                last_name='User',
                is_admin=True,
                is_verified=True,
                is_active=True
            )
            admin_user.set_password('admin123')
            db.session.add(admin_user)
            db.session.commit()
            print("✅ Admin user created (username: admin, password: admin123)")
    except Exception as e:
        # If tables don't exist yet, skip user creation
        print(f"Skipping admin user creation: {e}")
        db.session.rollback()
