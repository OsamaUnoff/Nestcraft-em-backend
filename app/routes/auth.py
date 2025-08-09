"""
Authentication API Routes
Handles user authentication and JWT token management
"""

from flask import Blueprint
from app.controllers.auth_controller import AuthController

auth_bp = Blueprint('auth', __name__)

# Register routes using controllers
auth_bp.add_url_rule('/register', 'register', AuthController.register, methods=['POST'])
auth_bp.add_url_rule('/login', 'login', AuthController.login, methods=['POST'])
auth_bp.add_url_rule('/logout', 'logout', AuthController.logout, methods=['POST'])
auth_bp.add_url_rule('/me', 'get_current_user', AuthController.get_current_user, methods=['GET'])
auth_bp.add_url_rule('/verify-token', 'verify_token', AuthController.verify_token, methods=['POST'])
auth_bp.add_url_rule('/change-password', 'change_password', AuthController.change_password, methods=['POST'])
auth_bp.add_url_rule('/test', 'test_endpoint', AuthController.test_endpoint, methods=['GET'])

