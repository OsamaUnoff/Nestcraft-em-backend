#!/usr/bin/env python3
"""
MySQL Database Setup for XAMPP
Creates the database and tables for NestCraft Email Marketing Platform
"""

import os
import sys
import pymysql
from werkzeug.security import generate_password_hash

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Set environment for MySQL
os.environ['FLASK_ENV'] = 'development'
os.environ['SKIP_DEFAULT_DATA'] = '1'

def create_database():
    """Create the MySQL database"""
    print('🔧 Setting up MySQL database for XAMPP...')
    
    # XAMPP default MySQL settings
    mysql_config = {
        'host': 'localhost',
        'port': 3306,
        'user': 'root',
        'password': '',  # XAMPP default has no password
        'charset': 'utf8mb4'
    }
    
    database_name = 'nestcraft_email_marketing'
    
    try:
        # Connect to MySQL server (without database)
        print('📡 Connecting to MySQL server...')
        connection = pymysql.connect(**mysql_config)
        cursor = connection.cursor()
        
        # Drop database if exists
        print(f'🗑️ Dropping database {database_name} if exists...')
        cursor.execute(f'DROP DATABASE IF EXISTS {database_name}')
        
        # Create new database
        print(f'🏗️ Creating database {database_name}...')
        cursor.execute(f'CREATE DATABASE {database_name} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci')
        
        print('✅ Database created successfully!')
        
        cursor.close()
        connection.close()
        
        return True
        
    except Exception as e:
        print(f'❌ Error creating database: {e}')
        return False

def create_tables_and_admin():
    """Create tables and admin user"""
    try:
        from app import create_app
        from app.database import db
        from app.config import config
        
        # Import all models explicitly
        from app.models.user import User
        from app.models.smtp import SMTPAccount, Connection
        from app.models.recipient import RecipientList, Recipient
        from app.models.campaign import BulkCampaign, SingleEmail, CampaignRecipient, CampaignLog
        from app.models.template import EmailTemplate
        from app.models.settings import Settings, EmailLimits, SpamCheckResult
        
        print('🏗️ Creating tables with Flask-SQLAlchemy...')
        
        # Create app
        app_config = config.get('development', config['default'])
        app = create_app(app_config)
        
        with app.app_context():
            print('📋 Creating all tables...')
            db.create_all()
            
            # Verify tables were created
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            print(f'📊 Created tables: {tables}')
            
            if tables:
                print('✅ Tables created successfully!')
                
                # Create admin user
                print('👤 Creating admin user...')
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
                
                print('✅ Admin user created successfully!')
                print('🔐 Admin credentials: admin@gmail.com / admin@569')
                
                return True
            else:
                print('❌ No tables were created!')
                return False
                
    except Exception as e:
        print(f'❌ Error creating tables: {e}')
        return False

def main():
    """Main setup function"""
    print('🚀 NestCraft Email Marketing - MySQL Setup for XAMPP')
    print('=' * 60)
    
    # Step 1: Create database
    if not create_database():
        print('\n❌ Database creation failed!')
        sys.exit(1)
    
    # Step 2: Create tables and admin user
    if not create_tables_and_admin():
        print('\n❌ Table creation failed!')
        sys.exit(1)
    
    print('\n🎉 MySQL setup complete!')
    print('📋 Summary:')
    print('  • Database: nestcraft_email_marketing')
    print('  • Host: localhost:3306')
    print('  • User: root (no password)')
    print('  • Admin: admin@gmail.com / admin@569')
    print('\n🔗 Access phpMyAdmin: http://localhost/phpmyadmin')
    print('🚀 Start backend: python run.py')

if __name__ == '__main__':
    main()
