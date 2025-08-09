"""
API Routes Package
Contains all API routes for the NestCraft Email Marketing Platform
"""

from flask import Blueprint
from .auth import auth_bp
from .smtp import smtp_bp
# from .campaigns import campaigns_bp  # Temporarily disabled due to import issues
from .campaigns_jwt import campaigns_jwt_bp
from .recipients import recipients_bp
from .single_email_routes import single_email_bp
# from .users import users_bp
# from .templates import templates_bp
# from .uploads import uploads_bp

# Register all blueprints
def init_app(app):
    """Initialize all route blueprints"""
    from flask_wtf.csrf import CSRFProtect

    # Exempt API blueprints from CSRF protection
    csrf = app.extensions.get('csrf')
    if csrf:
        csrf.exempt(auth_bp)
        csrf.exempt(smtp_bp)
        # csrf.exempt(campaigns_bp)  # Temporarily disabled
        csrf.exempt(campaigns_jwt_bp)
        csrf.exempt(recipients_bp)
        csrf.exempt(single_email_bp)
        # csrf.exempt(users_bp)
        # csrf.exempt(templates_bp)
        # csrf.exempt(uploads_bp)

    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(smtp_bp, url_prefix='/api/smtp')
    # app.register_blueprint(campaigns_bp, url_prefix='/api/campaigns')  # Temporarily disabled
    app.register_blueprint(campaigns_jwt_bp, url_prefix='/api/campaigns')  # Use JWT version as main
    app.register_blueprint(recipients_bp, url_prefix='/api/recipients')
    app.register_blueprint(single_email_bp, url_prefix='/api/single-emails')
    # app.register_blueprint(users_bp, url_prefix='/api/users')
    # app.register_blueprint(templates_bp, url_prefix='/api/templates')
    # app.register_blueprint(uploads_bp, url_prefix='/api/uploads')

__all__ = [
    'auth_bp',
    'smtp_bp',
    'campaigns_bp',
    'recipients_bp',
    # 'users_bp',
    # 'templates_bp',
    # 'uploads_bp',
    'init_app'
]