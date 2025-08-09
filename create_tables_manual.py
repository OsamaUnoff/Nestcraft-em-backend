#!/usr/bin/env python3
"""
Manual Table Creation for MySQL
Creates tables manually using SQL commands
"""

import pymysql
from werkzeug.security import generate_password_hash

def create_tables_manually():
    """Create tables manually using SQL"""
    print('🔧 Creating tables manually in MySQL...')
    
    # XAMPP MySQL connection
    connection = pymysql.connect(
        host='localhost',
        port=3306,
        user='root',
        password='',
        database='nestcraft_email_marketing',
        charset='utf8mb4'
    )
    
    cursor = connection.cursor()
    
    try:
        # Create users table
        print('👤 Creating users table...')
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(80) UNIQUE NOT NULL,
            email VARCHAR(120) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            first_name VARCHAR(50),
            last_name VARCHAR(50),
            company VARCHAR(100),
            phone VARCHAR(20),
            is_active BOOLEAN DEFAULT TRUE,
            is_verified BOOLEAN DEFAULT FALSE,
            is_admin BOOLEAN DEFAULT FALSE,
            failed_login_attempts INT DEFAULT 0,
            locked_until DATETIME NULL,
            last_login DATETIME NULL,
            verification_token VARCHAR(255),
            reset_token VARCHAR(255),
            reset_token_expires DATETIME NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ''')
        
        # Create smtp_accounts table
        print('📧 Creating smtp_accounts table...')
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS smtp_accounts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(120) NOT NULL,
            smtp_server VARCHAR(255) NOT NULL,
            smtp_port INT NOT NULL,
            username VARCHAR(255) NOT NULL,
            password VARCHAR(255) NOT NULL,
            use_tls BOOLEAN DEFAULT TRUE,
            use_ssl BOOLEAN DEFAULT FALSE,
            is_active BOOLEAN DEFAULT TRUE,
            is_default BOOLEAN DEFAULT FALSE,
            provider VARCHAR(50),
            daily_limit INT DEFAULT 500,
            hourly_limit INT DEFAULT 50,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ''')
        
        # Create recipient_lists table
        print('📋 Creating recipient_lists table...')
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS recipient_lists (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            name VARCHAR(100) NOT NULL,
            description TEXT,
            recipient_count INT DEFAULT 0,
            is_active BOOLEAN DEFAULT TRUE,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ''')
        
        # Create recipients table
        print('👥 Creating recipients table...')
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS recipients (
            id INT AUTO_INCREMENT PRIMARY KEY,
            list_id INT NOT NULL,
            email VARCHAR(120) NOT NULL,
            first_name VARCHAR(50),
            last_name VARCHAR(50),
            phone VARCHAR(20),
            company VARCHAR(100),
            is_active BOOLEAN DEFAULT TRUE,
            is_subscribed BOOLEAN DEFAULT TRUE,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            FOREIGN KEY (list_id) REFERENCES recipient_lists(id) ON DELETE CASCADE,
            UNIQUE KEY unique_email_per_list (list_id, email)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ''')
        
        # Create campaigns table
        print('📧 Creating campaigns table...')
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS campaigns (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            name VARCHAR(200) NOT NULL,
            subject VARCHAR(255) NOT NULL,
            content TEXT NOT NULL,
            from_name VARCHAR(100) NOT NULL,
            from_email VARCHAR(120) NOT NULL,
            reply_to VARCHAR(120),
            smtp_account_id INT NOT NULL,
            status ENUM('draft', 'scheduled', 'sending', 'sent', 'paused', 'cancelled') DEFAULT 'draft',
            scheduled_at DATETIME NULL,
            sent_at DATETIME NULL,
            recipient_count INT DEFAULT 0,
            sent_count INT DEFAULT 0,
            failed_count INT DEFAULT 0,
            open_count INT DEFAULT 0,
            click_count INT DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (smtp_account_id) REFERENCES smtp_accounts(id) ON DELETE RESTRICT
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ''')
        
        # Create email_templates table
        print('📄 Creating email_templates table...')
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS email_templates (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            name VARCHAR(100) NOT NULL,
            subject VARCHAR(255),
            content TEXT NOT NULL,
            description TEXT,
            category VARCHAR(50) DEFAULT 'general',
            is_active BOOLEAN DEFAULT TRUE,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ''')
        
        # Create settings table
        print('⚙️ Creating settings table...')
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            id INT AUTO_INCREMENT PRIMARY KEY,
            daily_email_limit INT DEFAULT 1000,
            hourly_email_limit INT DEFAULT 100,
            max_contacts INT DEFAULT 10000,
            max_smtp_accounts INT DEFAULT 10,
            spam_check_enabled BOOLEAN DEFAULT TRUE,
            spam_threshold DECIMAL(3,2) DEFAULT 0.5,
            default_sender_name VARCHAR(100) DEFAULT 'NestCraft',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ''')
        
        # Commit all table creations
        connection.commit()
        
        # Verify tables were created
        cursor.execute('SHOW TABLES')
        tables = cursor.fetchall()
        table_names = [table[0] for table in tables]
        print(f'📊 Created tables: {table_names}')
        
        # Create admin user
        print('👤 Creating admin user...')
        password_hash = generate_password_hash('admin@569')
        cursor.execute('''
        INSERT INTO users 
        (username, email, password_hash, first_name, last_name, is_active, is_verified, is_admin)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ''', ('admin', 'admin@gmail.com', password_hash, 'Admin', 'User', True, True, True))
        
        # Create default settings
        print('⚙️ Creating default settings...')
        cursor.execute('''
        INSERT INTO settings (daily_email_limit, hourly_email_limit, max_contacts, max_smtp_accounts)
        VALUES (%s, %s, %s, %s)
        ''', (1000, 100, 10000, 10))
        
        connection.commit()
        
        print('✅ All tables and data created successfully!')
        return True
        
    except Exception as e:
        print(f'❌ Error creating tables: {e}')
        connection.rollback()
        return False
        
    finally:
        cursor.close()
        connection.close()

if __name__ == '__main__':
    print('🚀 Manual MySQL Table Creation')
    print('=' * 40)
    
    if create_tables_manually():
        print('\n🎉 Database setup complete!')
        print('🔐 Admin credentials: admin@gmail.com / admin@569')
        print('🔗 phpMyAdmin: http://localhost/phpmyadmin')
    else:
        print('\n❌ Database setup failed!')
