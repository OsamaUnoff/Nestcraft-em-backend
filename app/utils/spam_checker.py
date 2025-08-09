"""
Spam Checker Utility
Analyzes email content for spam indicators and provides spam score
"""

import re
import json
from typing import Dict, List, Tuple
from urllib.parse import urlparse
import html

class SpamChecker:
    """Email spam checker with comprehensive analysis"""
    
    def __init__(self):
        # Spam trigger words and phrases
        self.spam_words = {
            'high': [
                'free', 'limited time', 'act now', 'urgent', 'exclusive offer',
                'click here', 'buy now', 'money back', 'guarantee', 'winner',
                'congratulations', 'lottery', 'prize', 'cash', 'million',
                'viagra', 'cialis', 'weight loss', 'diet pills', 'enlarge',
                'make money fast', 'work from home', 'earn money', 'investment',
                'loan', 'credit card', 'debt', 'refinance', 'mortgage'
            ],
            'medium': [
                'offer', 'discount', 'sale', 'special', 'deal', 'save',
                'subscribe', 'unsubscribe', 'newsletter', 'promotion',
                'marketing', 'advertisement', 'spam', 'opt-in', 'opt-out'
            ],
            'low': [
                'newsletter', 'update', 'information', 'details', 'contact',
                'support', 'help', 'service', 'product', 'company'
            ]
        }
        
        # HTML spam indicators
        self.html_spam_indicators = [
            r'<font[^>]*color\s*=\s*["\']?(red|green|blue|yellow)["\']?[^>]*>',
            r'<marquee[^>]*>',
            r'<blink[^>]*>',
            r'background\s*:\s*url\s*\(',
            r'<table[^>]*width\s*=\s*["\']?100%["\']?[^>]*>',
            r'<img[^>]*width\s*=\s*["\']?1["\']?[^>]*>',  # 1px images
            r'<div[^>]*style\s*=\s*["\'][^"\']*position\s*:\s*absolute[^"\']*["\'][^>]*>'
        ]
        
        # Link spam indicators
        self.link_spam_indicators = [
            r'http://[^\s]*\.(ru|cn|tk|ml|ga|cf|gq|co|cc|biz|info)',
            r'bit\.ly|tinyurl\.com|goo\.gl|t\.co',
            r'click\s*here|click\s*now|click\s*this'
        ]
        
        # Subject line spam indicators
        self.subject_spam_indicators = [
            r'\b(free|urgent|exclusive|limited|act\s*now|buy\s*now)\b',
            r'[A-Z]{3,}',  # ALL CAPS
            r'[!]{2,}',  # Multiple exclamation marks
            r'\$\d+',  # Dollar amounts
            r'\d+%',  # Percentages
        ]

    def check_spam(self, subject: str, content: str, from_email: str = None, from_name: str = None) -> Dict:
        """
        Comprehensive spam check for email content
        
        Returns:
            Dict with spam_score (0-10) and issues list
        """
        issues = []
        score = 0.0
        
        # Check subject line
        subject_issues = self._check_subject(subject)
        issues.extend(subject_issues)
        score += len([i for i in subject_issues if i['severity'] == 'high']) * 2.0
        score += len([i for i in subject_issues if i['severity'] == 'medium']) * 1.0
        score += len([i for i in subject_issues if i['severity'] == 'low']) * 0.5
        
        # Check content
        content_issues = self._check_content(content)
        issues.extend(content_issues)
        score += len([i for i in content_issues if i['severity'] == 'high']) * 1.5
        score += len([i for i in content_issues if i['severity'] == 'medium']) * 0.75
        score += len([i for i in content_issues if i['severity'] == 'low']) * 0.25
        
        # Check sender information
        if from_email or from_name:
            sender_issues = self._check_sender(from_email, from_name)
            issues.extend(sender_issues)
            score += len([i for i in sender_issues if i['severity'] == 'high']) * 1.0
            score += len([i for i in sender_issues if i['severity'] == 'medium']) * 0.5
        
        # Check HTML structure
        html_issues = self._check_html_structure(content)
        issues.extend(html_issues)
        score += len([i for i in html_issues if i['severity'] == 'high']) * 1.0
        score += len([i for i in html_issues if i['severity'] == 'medium']) * 0.5
        
        # Check links
        link_issues = self._check_links(content)
        issues.extend(link_issues)
        score += len([i for i in link_issues if i['severity'] == 'high']) * 1.5
        score += len([i for i in link_issues if i['severity'] == 'medium']) * 0.75
        
        # Normalize score to 0-10 range
        score = min(score, 10.0)
        
        # Determine overall risk level
        if score >= 7.0:
            risk_level = 'high'
        elif score >= 4.0:
            risk_level = 'medium'
        elif score >= 2.0:
            risk_level = 'low'
        else:
            risk_level = 'very_low'
        
        return {
            'spam_score': round(score, 2),
            'risk_level': risk_level,
            'issues': issues,
            'total_issues': len(issues),
            'high_priority_issues': len([i for i in issues if i['severity'] == 'high']),
            'medium_priority_issues': len([i for i in issues if i['severity'] == 'medium']),
            'low_priority_issues': len([i for i in issues if i['severity'] == 'low'])
        }

    def _check_subject(self, subject: str) -> List[Dict]:
        """Check subject line for spam indicators"""
        issues = []
        
        if not subject:
            return issues
            
        subject_lower = subject.lower()
        
        # Check for spam words
        for severity, words in self.spam_words.items():
            for word in words:
                if word in subject_lower:
                    issues.append({
                        'type': 'spam_word',
                        'severity': severity,
                        'message': f'Subject contains spam word: "{word}"',
                        'details': {'word': word, 'severity': severity}
                    })
        
        # Check for ALL CAPS
        if subject.isupper() and len(subject) > 10:
            issues.append({
                'type': 'all_caps',
                'severity': 'medium',
                'message': 'Subject is in ALL CAPS',
                'details': {'subject': subject}
            })
        
        # Check for multiple exclamation marks
        if subject.count('!') >= 2:
            issues.append({
                'type': 'excessive_punctuation',
                'severity': 'medium',
                'message': 'Subject contains multiple exclamation marks',
                'details': {'exclamation_count': subject.count('!')}
            })
        
        # Check for excessive numbers
        numbers = re.findall(r'\d+', subject)
        if len(numbers) >= 3:
            issues.append({
                'type': 'excessive_numbers',
                'severity': 'low',
                'message': 'Subject contains many numbers',
                'details': {'number_count': len(numbers)}
            })
        
        return issues

    def _check_content(self, content: str) -> List[Dict]:
        """Check email content for spam indicators"""
        issues = []
        
        if not content:
            return issues
            
        content_lower = content.lower()
        
        # Check for spam words
        for severity, words in self.spam_words.items():
            for word in words:
                if word in content_lower:
                    count = content_lower.count(word)
                    if count >= 2:  # Only flag if word appears multiple times
                        issues.append({
                            'type': 'spam_word',
                            'severity': severity,
                            'message': f'Content contains spam word "{word}" {count} times',
                            'details': {'word': word, 'count': count, 'severity': severity}
                        })
        
        # Check for excessive links
        links = re.findall(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', content)
        if len(links) > 5:
            issues.append({
                'type': 'excessive_links',
                'severity': 'medium',
                'message': f'Content contains {len(links)} links',
                'details': {'link_count': len(links)}
            })
        
        # Check for image-to-text ratio
        img_tags = re.findall(r'<img[^>]*>', content, re.IGNORECASE)
        text_content = re.sub(r'<[^>]+>', '', content)  # Remove HTML tags
        text_length = len(text_content.strip())
        
        if img_tags and text_length < 100:
            issues.append({
                'type': 'image_heavy',
                'severity': 'medium',
                'message': 'Content is image-heavy with little text',
                'details': {'image_count': len(img_tags), 'text_length': text_length}
            })
        
        return issues

    def _check_sender(self, from_email: str, from_name: str) -> List[Dict]:
        """Check sender information for spam indicators"""
        issues = []
        
        if from_email:
            # Check for suspicious email domains
            domain = from_email.split('@')[-1] if '@' in from_email else ''
            suspicious_domains = ['gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com']
            
            if domain.lower() in suspicious_domains:
                issues.append({
                    'type': 'personal_email',
                    'severity': 'low',
                    'message': f'Sender uses personal email domain: {domain}',
                    'details': {'domain': domain}
                })
        
        if from_name:
            # Check for suspicious sender names
            suspicious_names = ['admin', 'support', 'noreply', 'info', 'sales', 'marketing']
            if from_name.lower() in suspicious_names:
                issues.append({
                    'type': 'generic_sender',
                    'severity': 'low',
                    'message': f'Sender uses generic name: {from_name}',
                    'details': {'name': from_name}
                })
        
        return issues

    def _check_html_structure(self, content: str) -> List[Dict]:
        """Check HTML structure for spam indicators"""
        issues = []
        
        if not content or '<html' not in content.lower():
            return issues
        
        # Check for spam HTML patterns
        for pattern in self.html_spam_indicators:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                issues.append({
                    'type': 'spam_html',
                    'severity': 'medium',
                    'message': 'Content contains suspicious HTML patterns',
                    'details': {'pattern': pattern, 'matches': len(matches)}
                })
        
        # Check for excessive formatting
        font_tags = re.findall(r'<font[^>]*>', content, re.IGNORECASE)
        if len(font_tags) > 10:
            issues.append({
                'type': 'excessive_formatting',
                'severity': 'low',
                'message': 'Content contains excessive font formatting',
                'details': {'font_tag_count': len(font_tags)}
            })
        
        return issues

    def _check_links(self, content: str) -> List[Dict]:
        """Check links for spam indicators"""
        issues = []
        
        if not content:
            return issues
        
        # Find all links
        links = re.findall(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', content)
        
        for link in links:
            # Check for suspicious domains
            try:
                domain = urlparse(link).netloc.lower()
                
                # Check for suspicious TLDs
                suspicious_tlds = ['.ru', '.cn', '.tk', '.ml', '.ga', '.cf', '.gq', '.co', '.cc', '.biz', '.info']
                if any(tld in domain for tld in suspicious_tlds):
                    issues.append({
                        'type': 'suspicious_domain',
                        'severity': 'high',
                        'message': f'Link contains suspicious domain: {domain}',
                        'details': {'link': link, 'domain': domain}
                    })
                
                # Check for URL shorteners
                shorteners = ['bit.ly', 'tinyurl.com', 'goo.gl', 't.co', 'is.gd', 'v.gd']
                if any(shortener in domain for shortener in shorteners):
                    issues.append({
                        'type': 'url_shortener',
                        'severity': 'medium',
                        'message': f'Link uses URL shortener: {domain}',
                        'details': {'link': link, 'domain': domain}
                    })
                    
            except Exception:
                continue
        
        return issues

    def get_recommendations(self, issues: List[Dict]) -> List[str]:
        """Get recommendations to improve spam score"""
        recommendations = []
        
        high_issues = [i for i in issues if i['severity'] == 'high']
        medium_issues = [i for i in issues if i['severity'] == 'medium']
        
        if high_issues:
            recommendations.append("⚠️ High priority: Address high-severity spam indicators immediately")
        
        if medium_issues:
            recommendations.append("⚠️ Medium priority: Consider reducing medium-severity spam indicators")
        
        # Specific recommendations based on issue types
        issue_types = [i['type'] for i in issues]
        
        if 'spam_word' in issue_types:
            recommendations.append("📝 Replace spam trigger words with more professional alternatives")
        
        if 'all_caps' in issue_types:
            recommendations.append("📝 Avoid using ALL CAPS in subject lines")
        
        if 'excessive_links' in issue_types:
            recommendations.append("🔗 Reduce the number of links in your email")
        
        if 'suspicious_domain' in issue_types:
            recommendations.append("🌐 Use reputable domains for links")
        
        if 'url_shortener' in issue_types:
            recommendations.append("🔗 Use direct links instead of URL shorteners")
        
        if 'image_heavy' in issue_types:
            recommendations.append("📸 Add more text content to balance images")
        
        return recommendations

# Global instance
spam_checker = SpamChecker()
