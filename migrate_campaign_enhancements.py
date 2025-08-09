#!/usr/bin/env python3
"""
Migration script to add enhanced features to campaigns table
"""

import os
import sys
import sqlite3
from pathlib import Path

def migrate_campaign_enhancements():
    """Add enhanced features to campaigns table"""
    try:
        print("Starting campaign enhancements migration...")
        
        # Find the database file
        possible_db_files = [
            Path("instance/nestcraft.db"),
            Path("instance/nestcraft_dev.db"),
            Path("instance/nestcraft_email_marketing.db")
        ]
        
        db_path = None
        for db_file in possible_db_files:
            if db_file.exists():
                db_path = db_file
                break
        
        if not db_path:
            print("Database file not found. Please ensure the application has been run at least once.")
            return
        
        print(f"Using database: {db_path}")
        
        # Connect to database
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check if campaign table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='campaign'")
        if not cursor.fetchone():
            print("Campaign table not found. Please run the application first to create tables.")
            return
        
        # Get existing columns
        cursor.execute("PRAGMA table_info(campaign)")
        existing_columns = [row[1] for row in cursor.fetchall()]
        
        # New columns to add
        new_columns = [
            # Spam checking
            ('spam_score', 'REAL DEFAULT 0.0'),
            ('spam_checked', 'BOOLEAN DEFAULT 0'),
            ('spam_issues', 'TEXT'),
            
            # File attachments
            ('attachments', 'TEXT'),
            
            # Campaign settings
            ('track_opens', 'BOOLEAN DEFAULT 1'),
            ('track_clicks', 'BOOLEAN DEFAULT 1'),
            ('unsubscribe_link', 'BOOLEAN DEFAULT 1'),
            ('custom_unsubscribe_url', 'TEXT'),
            
            # Template and personalization
            ('template_id', 'INTEGER'),
            ('personalization_fields', 'TEXT'),
            
            # A/B testing
            ('ab_test_enabled', 'BOOLEAN DEFAULT 0'),
            ('ab_test_type', 'TEXT'),
            ('ab_test_variants', 'TEXT'),
            ('ab_test_winner', 'TEXT'),
            
            # Advanced settings
            ('send_rate_limit', 'INTEGER DEFAULT 0'),
            ('timezone', 'TEXT DEFAULT \'UTC\''),
            ('priority', 'TEXT DEFAULT \'normal\'')
        ]
        
        # Add columns that don't exist
        for column_name, column_definition in new_columns:
            if column_name not in existing_columns:
                print(f"Adding column: {column_name}")
                sql = f"ALTER TABLE campaign ADD COLUMN {column_name} {column_definition}"
                cursor.execute(sql)
            else:
                print(f"Column {column_name} already exists, skipping...")
        
        # Commit changes
        conn.commit()
        print("Migration completed successfully!")
        
        # Show current table structure
        print("\nCurrent campaign table structure:")
        cursor.execute("PRAGMA table_info(campaign)")
        columns = cursor.fetchall()
        for col in columns:
            print(f"  - {col[1]}: {col[2]}")
        
        conn.close()
        
    except Exception as e:
        print(f"Migration failed: {str(e)}")
        if 'conn' in locals():
            conn.rollback()
            conn.close()
        raise

if __name__ == '__main__':
    migrate_campaign_enhancements()
