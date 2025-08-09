import imaplib
import email
import ssl
import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import logging
from .models import Connection

logger = logging.getLogger(__name__)

class EmailDeliveryChecker:
    """Check email delivery status in inbox and spam folders"""
    
    def __init__(self):
        self.imap_connection = None
        
    def connect_imap(self, email_address: str, password: str) -> bool:
        """Connect to IMAP server"""
        try:
            connection = Connection.query.first()
            if not connection:
                logger.error("No IMAP connection configured")
                return False
            
            # Create IMAP connection
            if connection.imap_port == 993:
                self.imap_connection = imaplib.IMAP4_SSL(
                    connection.incoming_hostname, 
                    connection.imap_port
                )
            else:
                self.imap_connection = imaplib.IMAP4(
                    connection.incoming_hostname, 
                    connection.imap_port
                )
                self.imap_connection.starttls(ssl.create_default_context())
            
            # Login
            self.imap_connection.login(email_address, password)
            logger.info(f"Successfully connected to IMAP for {email_address}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to IMAP: {str(e)}")
            return False
    
    def disconnect_imap(self):
        """Disconnect from IMAP server"""
        try:
            if self.imap_connection:
                self.imap_connection.close()
                self.imap_connection.logout()
                self.imap_connection = None
        except Exception as e:
            logger.error(f"Error disconnecting from IMAP: {str(e)}")
    
    def check_email_delivery(self, recipient_email: str, subject: str, 
                           sent_time: datetime, sender_email: str) -> Dict:
        """
        Check if email was delivered to inbox or spam folder
        
        Args:
            recipient_email: Email address to check
            subject: Subject line of the sent email
            sent_time: When the email was sent
            sender_email: Sender's email address
            
        Returns:
            Dict with delivery status information
        """
        result = {
            'delivered': False,
            'location': None,  # 'inbox', 'spam', 'junk', etc.
            'found_in_folders': [],
            'delivery_time': None,
            'message_id': None,
            'error': None
        }
        
        if not self.imap_connection:
            result['error'] = "No IMAP connection available"
            return result
        
        try:
            # Define folders to check (common folder names)
            folders_to_check = [
                'INBOX',
                'Spam',
                'Junk',
                'Junk E-mail',
                '[Gmail]/Spam',
                'INBOX.Spam',
                'INBOX.Junk'
            ]
            
            # Get list of available folders
            available_folders = self._get_available_folders()
            
            # Filter to only check folders that exist
            existing_folders = []
            for folder in folders_to_check:
                if any(folder.lower() in af.lower() for af in available_folders):
                    existing_folders.append(folder)
            
            # If no specific folders found, check all available folders
            if not existing_folders:
                existing_folders = available_folders[:10]  # Limit to first 10 folders
            
            # Search for the email in each folder
            for folder in existing_folders:
                try:
                    found = self._search_email_in_folder(
                        folder, recipient_email, subject, sent_time, sender_email
                    )
                    
                    if found:
                        result['delivered'] = True
                        result['found_in_folders'].append(folder)
                        result['message_id'] = found.get('message_id')
                        result['delivery_time'] = found.get('delivery_time')
                        
                        # Determine primary location
                        if not result['location']:
                            if 'inbox' in folder.lower():
                                result['location'] = 'inbox'
                            elif any(spam_word in folder.lower() for spam_word in ['spam', 'junk']):
                                result['location'] = 'spam'
                            else:
                                result['location'] = folder.lower()
                
                except Exception as e:
                    logger.warning(f"Error checking folder {folder}: {str(e)}")
                    continue
            
            return result
            
        except Exception as e:
            logger.error(f"Error checking email delivery: {str(e)}")
            result['error'] = str(e)
            return result
    
    def _get_available_folders(self) -> List[str]:
        """Get list of available IMAP folders"""
        try:
            status, folders = self.imap_connection.list()
            if status != 'OK':
                return ['INBOX']
            
            folder_names = []
            for folder in folders:
                # Parse folder name from IMAP response
                folder_str = folder.decode() if isinstance(folder, bytes) else folder
                # Extract folder name (usually after the last quote)
                parts = folder_str.split('"')
                if len(parts) >= 3:
                    folder_names.append(parts[-2])
                else:
                    # Fallback parsing
                    folder_names.append(folder_str.split()[-1])
            
            return folder_names
            
        except Exception as e:
            logger.error(f"Error getting folder list: {str(e)}")
            return ['INBOX']
    
    def _search_email_in_folder(self, folder: str, recipient_email: str, 
                               subject: str, sent_time: datetime, 
                               sender_email: str) -> Optional[Dict]:
        """Search for specific email in a folder"""
        try:
            # Select folder
            status, _ = self.imap_connection.select(folder, readonly=True)
            if status != 'OK':
                return None
            
            # Create search criteria
            search_criteria = []
            
            # Search by sender
            search_criteria.append(f'FROM "{sender_email}"')
            
            # Search by subject (partial match)
            subject_words = subject.split()[:3]  # First 3 words
            for word in subject_words:
                if len(word) > 3:  # Only search meaningful words
                    search_criteria.append(f'SUBJECT "{word}"')
            
            # Search by date (within 24 hours of sent time)
            date_from = (sent_time - timedelta(hours=1)).strftime('%d-%b-%Y')
            date_to = (sent_time + timedelta(hours=23)).strftime('%d-%b-%Y')
            search_criteria.append(f'SINCE "{date_from}"')
            search_criteria.append(f'BEFORE "{date_to}"')
            
            # Combine criteria
            search_query = ' '.join(search_criteria)
            
            # Search for emails
            status, message_ids = self.imap_connection.search(None, search_query)
            if status != 'OK' or not message_ids[0]:
                return None
            
            # Check each found email
            for msg_id in message_ids[0].split():
                try:
                    # Fetch email
                    status, msg_data = self.imap_connection.fetch(msg_id, '(RFC822)')
                    if status != 'OK':
                        continue
                    
                    # Parse email
                    email_message = email.message_from_bytes(msg_data[0][1])
                    
                    # Verify it's the right email
                    if self._verify_email_match(email_message, subject, sender_email):
                        return {
                            'message_id': email_message.get('Message-ID'),
                            'delivery_time': self._parse_email_date(email_message.get('Date')),
                            'folder': folder
                        }
                
                except Exception as e:
                    logger.warning(f"Error processing message {msg_id}: {str(e)}")
                    continue
            
            return None
            
        except Exception as e:
            logger.error(f"Error searching in folder {folder}: {str(e)}")
            return None
    
    def _verify_email_match(self, email_message, expected_subject: str, 
                           expected_sender: str) -> bool:
        """Verify if the email matches our criteria"""
        try:
            # Check sender
            sender = email_message.get('From', '')
            if expected_sender.lower() not in sender.lower():
                return False
            
            # Check subject (fuzzy match)
            actual_subject = email_message.get('Subject', '')
            expected_words = set(expected_subject.lower().split())
            actual_words = set(actual_subject.lower().split())
            
            # At least 50% of words should match
            if len(expected_words) > 0:
                match_ratio = len(expected_words.intersection(actual_words)) / len(expected_words)
                if match_ratio < 0.5:
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error verifying email match: {str(e)}")
            return False
    
    def _parse_email_date(self, date_str: str) -> Optional[datetime]:
        """Parse email date string to datetime"""
        if not date_str:
            return None
        
        try:
            # Parse RFC 2822 date format
            return email.utils.parsedate_to_datetime(date_str)
        except Exception as e:
            logger.error(f"Error parsing email date {date_str}: {str(e)}")
            return None
    
    def bulk_check_delivery(self, email_list: List[Dict]) -> List[Dict]:
        """
        Check delivery status for multiple emails
        
        Args:
            email_list: List of dicts with keys: recipient_email, subject, sent_time, sender_email
            
        Returns:
            List of delivery status results
        """
        results = []
        
        for email_info in email_list:
            try:
                result = self.check_email_delivery(
                    email_info['recipient_email'],
                    email_info['subject'],
                    email_info['sent_time'],
                    email_info['sender_email']
                )
                result['recipient_email'] = email_info['recipient_email']
                results.append(result)
                
            except Exception as e:
                logger.error(f"Error checking delivery for {email_info.get('recipient_email')}: {str(e)}")
                results.append({
                    'recipient_email': email_info.get('recipient_email'),
                    'delivered': False,
                    'error': str(e)
                })
        
        return results
    
    def get_delivery_statistics(self, campaign_id: int) -> Dict:
        """Get delivery statistics for a campaign"""
        try:
            from .models import CampaignRecipient, BulkCampaign
            
            campaign = BulkCampaign.query.get(campaign_id)
            if not campaign:
                return {'error': 'Campaign not found'}
            
            # Get sent emails
            sent_recipients = CampaignRecipient.query.filter_by(
                campaign_id=campaign_id,
                status='sent'
            ).all()
            
            if not sent_recipients:
                return {
                    'total_sent': 0,
                    'checked': 0,
                    'delivered_to_inbox': 0,
                    'delivered_to_spam': 0,
                    'not_found': 0,
                    'delivery_rate': 0,
                    'inbox_rate': 0,
                    'spam_rate': 0
                }
            
            # Check delivery for each sent email
            email_list = []
            for recipient in sent_recipients:
                if recipient.sent_at:
                    email_list.append({
                        'recipient_email': recipient.recipient.email,
                        'subject': campaign.subject,
                        'sent_time': recipient.sent_at,
                        'sender_email': campaign.sender_email
                    })
            
            # Perform bulk check
            delivery_results = self.bulk_check_delivery(email_list)
            
            # Calculate statistics
            total_sent = len(delivery_results)
            delivered_to_inbox = sum(1 for r in delivery_results if r.get('location') == 'inbox')
            delivered_to_spam = sum(1 for r in delivery_results if r.get('location') == 'spam')
            delivered_total = sum(1 for r in delivery_results if r.get('delivered'))
            not_found = total_sent - delivered_total
            
            return {
                'total_sent': total_sent,
                'checked': len(delivery_results),
                'delivered_to_inbox': delivered_to_inbox,
                'delivered_to_spam': delivered_to_spam,
                'delivered_total': delivered_total,
                'not_found': not_found,
                'delivery_rate': (delivered_total / total_sent * 100) if total_sent > 0 else 0,
                'inbox_rate': (delivered_to_inbox / total_sent * 100) if total_sent > 0 else 0,
                'spam_rate': (delivered_to_spam / total_sent * 100) if total_sent > 0 else 0,
                'results': delivery_results
            }
            
        except Exception as e:
            logger.error(f"Error getting delivery statistics: {str(e)}")
            return {'error': str(e)}

# Global instance
email_checker = EmailDeliveryChecker()
