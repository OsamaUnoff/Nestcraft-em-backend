#!/usr/bin/env python3
"""
Campaign Sender Service
Processes and sends campaign emails
"""

import sys
import os
import time
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Set environment for development
os.environ['FLASK_ENV'] = 'development'

from app import create_app
from app.models import BulkCampaign, SMTPAccount, RecipientList, Recipient
from app.database import db
from app.config import config

def send_campaign_emails(campaign_id):
    """Send emails for a specific campaign"""
    env = os.environ.get('FLASK_ENV', 'development')
    app_config = config.get(env, config['default'])
    app = create_app(app_config)
    
    with app.app_context():
        # Get campaign
        campaign = BulkCampaign.query.get(campaign_id)
        if not campaign:
            print(f"❌ Campaign {campaign_id} not found!")
            return False
        
        print(f"🚀 Processing Campaign: {campaign.name}")
        print(f"   Status: {campaign.status}")
        print(f"   Subject: {campaign.subject}")
        
        # Check if campaign is ready to send
        if campaign.status not in ['draft', 'scheduled']:
            print(f"⚠️ Campaign status is '{campaign.status}' - resetting to draft")
            campaign.status = 'draft'
            campaign.sent_count = 0
            campaign.failed_count = 0
            db.session.commit()
        
        # Get SMTP account
        smtp_account = SMTPAccount.query.get(campaign.smtp_account_id)
        if not smtp_account or not smtp_account.is_active:
            print(f"❌ SMTP account not found or inactive!")
            campaign.status = 'failed'
            db.session.commit()
            return False
        
        print(f"📧 Using SMTP: {smtp_account.email} ({smtp_account.provider})")
        
        # Test SMTP connection first
        try:
            success, message = smtp_account.test_connection()
            if not success:
                print(f"❌ SMTP connection failed: {message}")
                campaign.status = 'failed'
                db.session.commit()
                return False
            print(f"✅ SMTP connection successful")
        except Exception as e:
            print(f"❌ SMTP test error: {e}")
            campaign.status = 'failed'
            db.session.commit()
            return False
        
        # Get recipients
        if not campaign.recipient_list_id:
            print(f"❌ No recipient list assigned!")
            campaign.status = 'failed'
            db.session.commit()
            return False
        
        recipient_list = RecipientList.query.get(campaign.recipient_list_id)
        if not recipient_list:
            print(f"❌ Recipient list not found!")
            campaign.status = 'failed'
            db.session.commit()
            return False
        
        recipients = Recipient.query.filter_by(
            list_id=recipient_list.id,
            is_active=True
        ).all()
        
        if not recipients:
            print(f"❌ No active recipients found!")
            campaign.status = 'failed'
            db.session.commit()
            return False
        
        print(f"👥 Found {len(recipients)} active recipients")
        
        # Update campaign status
        campaign.status = 'sending'
        campaign.recipient_count = len(recipients)
        campaign.sent_count = 0
        campaign.failed_count = 0
        db.session.commit()
        
        # Send emails
        sent_count = 0
        failed_count = 0
        
        for i, recipient in enumerate(recipients, 1):
            print(f"📤 Sending {i}/{len(recipients)}: {recipient.email}")
            
            try:
                # Create email message
                msg = MIMEMultipart('alternative')
                msg['Subject'] = campaign.subject
                msg['From'] = f"{campaign.from_name} <{campaign.from_email}>"
                msg['To'] = recipient.email
                msg['Reply-To'] = campaign.reply_to or campaign.from_email
                
                # Personalize content
                content = campaign.content
                if recipient.first_name:
                    content = content.replace('{{first_name}}', recipient.first_name)
                if recipient.last_name:
                    content = content.replace('{{last_name}}', recipient.last_name)
                if recipient.email:
                    content = content.replace('{{email}}', recipient.email)
                
                # Create HTML and text parts
                html_part = MIMEText(content, 'html')
                msg.attach(html_part)
                
                # Send email
                if smtp_account.use_ssl:
                    server = smtplib.SMTP_SSL(smtp_account.smtp_server, smtp_account.smtp_port)
                else:
                    server = smtplib.SMTP(smtp_account.smtp_server, smtp_account.smtp_port)
                    if smtp_account.use_tls:
                        server.starttls()
                
                # Login and send
                password = smtp_account.get_password()
                server.login(smtp_account.email, password)
                server.send_message(msg)
                server.quit()
                
                sent_count += 1
                print(f"   ✅ Sent successfully")
                
                # Update progress
                campaign.sent_count = sent_count
                db.session.commit()
                
                # Small delay between emails
                time.sleep(1)
                
            except Exception as e:
                failed_count += 1
                print(f"   ❌ Failed: {e}")
                
                # Update progress
                campaign.failed_count = failed_count
                db.session.commit()
        
        # Update final status
        if sent_count > 0:
            campaign.status = 'sent' if failed_count == 0 else 'completed'
        else:
            campaign.status = 'failed'
        
        campaign.sent_count = sent_count
        campaign.failed_count = failed_count
        db.session.commit()
        
        print(f"\n📊 Campaign Results:")
        print(f"   ✅ Sent: {sent_count}")
        print(f"   ❌ Failed: {failed_count}")
        print(f"   📈 Success Rate: {(sent_count/len(recipients)*100):.1f}%")
        print(f"   🏁 Final Status: {campaign.status}")
        
        return sent_count > 0

def process_all_pending_campaigns():
    """Process all campaigns that are ready to send"""
    env = os.environ.get('FLASK_ENV', 'development')
    app_config = config.get(env, config['default'])
    app = create_app(app_config)
    
    with app.app_context():
        print("🔍 Checking for pending campaigns...")
        
        # Find campaigns that need to be sent
        pending_campaigns = BulkCampaign.query.filter(
            BulkCampaign.status.in_(['draft', 'scheduled', 'sending'])
        ).all()
        
        if not pending_campaigns:
            print("ℹ️ No pending campaigns found")
            return
        
        print(f"📋 Found {len(pending_campaigns)} pending campaigns")
        
        for campaign in pending_campaigns:
            print(f"\n" + "="*50)
            success = send_campaign_emails(campaign.id)
            
            if success:
                print(f"✅ Campaign '{campaign.name}' processed successfully")
            else:
                print(f"❌ Campaign '{campaign.name}' failed")

def reset_stuck_campaigns():
    """Reset campaigns stuck in sending status"""
    env = os.environ.get('FLASK_ENV', 'development')
    app_config = config.get(env, config['default'])
    app = create_app(app_config)
    
    with app.app_context():
        print("🔄 Resetting stuck campaigns...")
        
        stuck_campaigns = BulkCampaign.query.filter_by(status='sending').all()
        
        for campaign in stuck_campaigns:
            print(f"   Resetting: {campaign.name}")
            campaign.status = 'draft'
            campaign.sent_count = 0
            campaign.failed_count = 0
        
        db.session.commit()
        print(f"✅ Reset {len(stuck_campaigns)} campaigns")

def main():
    """Main function"""
    print("🚀 Campaign Sender Service")
    print("=" * 40)
    
    # Reset any stuck campaigns first
    reset_stuck_campaigns()
    
    # Process all pending campaigns
    process_all_pending_campaigns()
    
    print("\n🎉 Campaign processing completed!")

if __name__ == '__main__':
    main()
