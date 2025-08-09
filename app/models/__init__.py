"""
Database Models Package
Contains all database models for the NestCraft Email Marketing Platform
"""

from .user import User
from .smtp import SMTPAccount, Connection
from .recipient import RecipientList, Recipient
from .campaign import BulkCampaign, SingleEmail, CampaignRecipient, CampaignLog
from .template import EmailTemplate
from .settings import Settings, EmailLimits, SpamCheckResult

__all__ = [
    'User',
    'SMTPAccount', 
    'Connection',
    'RecipientList',
    'Recipient',
    'BulkCampaign',
    'SingleEmail',
    'CampaignRecipient',
    'CampaignLog',
    'EmailTemplate',
    'Settings',
    'EmailLimits',
    'SpamCheckResult'
] 