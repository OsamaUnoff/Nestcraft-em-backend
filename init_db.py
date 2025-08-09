#!/usr/bin/env python3
"""
Database Initialization Script
Creates all database tables and adds default data
"""

import os
import sys

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Set environment
os.environ['FLASK_ENV'] = 'development'
os.environ['SKIP_DEFAULT_DATA'] = '1'

from app import create_app
from app.database import db
from app.config import config

# Import all models to register them with SQLAlchemy
from app.models.user import User
from app.models.smtp import SMTPAccount, Connection
from app.models.recipient import RecipientList, Recipient
from app.models.campaign import BulkCampaign, SingleEmail, CampaignRecipient, CampaignLog
from app.models.template import EmailTemplate
from app.models.settings import Settings, EmailLimits, SpamCheckResult

def init_database():
    """Initialize the database with all tables"""
    print('🔧 Initializing NestCraft Email Marketing Database...')
    
    # Create app
    app_config = config.get('development', config['default'])
    app = create_app(app_config)
    
    with app.app_context():
        print('📋 Dropping existing tables...')
        db.drop_all()
        
        print('🏗️ Creating all tables...')
        db.create_all()
        
        # Verify tables were created
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        print(f'📊 Created tables: {tables}')
        
        if tables:
            print('✅ Database initialization successful!')
            
            # Create admin user
            try:
                admin_user = User(
                    username='admin',
                    email='admin@gmail.com',
                    first_name='Admin',
                    last_name='User',
                    is_admin=True,
                    is_active=True,
                    is_verified=True
                )
                admin_user.set_password('admin@569')
                db.session.add(admin_user)
                db.session.commit()
                print('✅ Admin user created (username: admin, email: admin@gmail.com, password: admin@569)')
            except Exception as e:
                print(f'⚠️ Admin user creation failed: {e}')
                db.session.rollback()
        else:
            print('❌ No tables were created!')
            return False
    
    return True

if __name__ == '__main__':
    success = init_database()
    if success:
        print('\n🎉 Database initialization complete!')
        print('🔐 Admin credentials: admin@gmail.com / admin@569')
    else:
        print('\n❌ Database initialization failed!')
        sys.exit(1)
