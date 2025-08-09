import re
import json
from typing import Dict, List, Tuple

# Spam trigger words and phrases
SPAM_WORDS = {
    'high_risk': [
        'free money', 'get rich quick', 'make money fast', 'guaranteed income',
        'work from home', 'no experience necessary', 'earn extra cash',
        'click here now', 'act now', 'limited time offer', 'urgent',
        'congratulations', 'you have won', 'claim your prize',
        'viagra', 'cialis', 'weight loss', 'lose weight fast',
        'casino', 'gambling', 'lottery', 'winner',
        'refinance', 'mortgage', 'credit repair', 'debt relief',
        'investment opportunity', 'risk-free', 'guaranteed',
        'mlm', 'multi-level marketing', 'pyramid scheme'
    ],
    'medium_risk': [
        'free', 'discount', 'sale', 'offer', 'deal', 'promotion',
        'subscribe', 'unsubscribe', 'newsletter', 'marketing',
        'business opportunity', 'income', 'profit', 'money',
        'cash', 'credit', 'loan', 'finance', 'investment',
        'insurance', 'pharmacy', 'medication', 'pills',
        'dating', 'singles', 'meet', 'romance'
    ],
    'low_risk': [
        'buy now', 'order now', 'call now', 'visit our website',
        'special offer', 'limited time', 'expires soon',
        'satisfaction guaranteed', 'money back guarantee',
        'no obligation', 'risk free trial', 'free trial'
    ]
}

# Suspicious patterns
SUSPICIOUS_PATTERNS = [
    r'\$\$+',  # Multiple dollar signs
    r'!!!+',   # Multiple exclamation marks
    r'\b[A-Z]{3,}\b',  # Words in all caps (3+ letters)
    r'\b\d+%\s*(off|discount|savings?)\b',  # Percentage discounts
    r'\b(100%|completely|totally)\s+(free|guaranteed)\b',
    r'\b(no\s+)?(cost|fee|charge|payment)\b',
    r'\b(urgent|immediate|instant)\b',
    r'\b(limited|exclusive|special)\s+(time|offer)\b'
]

# Email structure issues
STRUCTURE_ISSUES = [
    'excessive_caps',
    'excessive_punctuation',
    'suspicious_links',
    'poor_formatting',
    'missing_unsubscribe',
    'suspicious_attachments'
]

def check_spam_content(subject: str, body: str) -> Dict:
    """
    Analyze email content for spam indicators
    Returns a dictionary with spam score and detailed analysis
    """
    result = {
        'score': 0.0,
        'probability': 0.0,
        'issues': [],
        'recommendations': [],
        'details': {
            'subject_score': 0.0,
            'body_score': 0.0,
            'structure_score': 0.0
        }
    }
    
    # Analyze subject line
    subject_analysis = analyze_text(subject, is_subject=True)
    result['details']['subject_score'] = subject_analysis['score']
    result['issues'].extend([f"Subject: {issue}" for issue in subject_analysis['issues']])
    
    # Analyze body content
    body_analysis = analyze_text(body, is_subject=False)
    result['details']['body_score'] = body_analysis['score']
    result['issues'].extend([f"Body: {issue}" for issue in body_analysis['issues']])
    
    # Analyze email structure
    structure_analysis = analyze_structure(subject, body)
    result['details']['structure_score'] = structure_analysis['score']
    result['issues'].extend([f"Structure: {issue}" for issue in structure_analysis['issues']])
    
    # Calculate overall score (0-10 scale)
    total_score = (
        result['details']['subject_score'] * 2.0 +  # Subject weighted more
        result['details']['body_score'] * 1.5 +
        result['details']['structure_score'] * 1.0
    ) / 4.5
    
    result['score'] = min(total_score, 10.0)
    result['probability'] = min(result['score'] / 10.0, 1.0)
    
    # Generate recommendations
    result['recommendations'] = generate_recommendations(result)
    
    return result

def analyze_text(text: str, is_subject: bool = False) -> Dict:
    """Analyze text content for spam indicators"""
    if not text:
        return {'score': 0.0, 'issues': []}
    
    text_lower = text.lower()
    issues = []
    score = 0.0
    
    # Check for spam words
    for risk_level, words in SPAM_WORDS.items():
        for word in words:
            if word in text_lower:
                if risk_level == 'high_risk':
                    score += 3.0
                    issues.append(f"High-risk spam word detected: '{word}'")
                elif risk_level == 'medium_risk':
                    score += 1.5
                    issues.append(f"Medium-risk spam word detected: '{word}'")
                else:  # low_risk
                    score += 0.5
                    issues.append(f"Low-risk spam word detected: '{word}'")
    
    # Check for suspicious patterns
    for pattern in SUSPICIOUS_PATTERNS:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            score += len(matches) * 0.5
            issues.append(f"Suspicious pattern found: {pattern}")
    
    # Subject-specific checks
    if is_subject:
        # Check subject length
        if len(text) > 100:
            score += 1.0
            issues.append("Subject line too long (>100 characters)")
        elif len(text) < 10:
            score += 0.5
            issues.append("Subject line too short (<10 characters)")
        
        # Check for excessive punctuation in subject
        punct_count = len(re.findall(r'[!?]{2,}', text))
        if punct_count > 0:
            score += punct_count * 1.0
            issues.append("Excessive punctuation in subject")
    
    return {'score': score, 'issues': issues}

def analyze_structure(subject: str, body: str) -> Dict:
    """Analyze email structure for spam indicators"""
    issues = []
    score = 0.0
    
    # Check for excessive capitalization
    if body:
        caps_ratio = sum(1 for c in body if c.isupper()) / len(body)
        if caps_ratio > 0.3:
            score += 2.0
            issues.append(f"Excessive capitalization ({caps_ratio:.1%})")
    
    # Check for excessive punctuation
    if body:
        punct_count = len(re.findall(r'[!]{3,}', body))
        if punct_count > 2:
            score += 1.5
            issues.append("Excessive exclamation marks")
    
    # Check for suspicious links
    link_patterns = [
        r'http://[^\s]+',  # HTTP links (not HTTPS)
        r'bit\.ly|tinyurl|t\.co',  # URL shorteners
        r'click\s+here',  # Generic click here text
    ]
    
    for pattern in link_patterns:
        matches = re.findall(pattern, body, re.IGNORECASE)
        if matches:
            score += len(matches) * 0.5
            issues.append(f"Suspicious links detected: {len(matches)}")
    
    # Check for missing unsubscribe (basic check)
    if body and 'unsubscribe' not in body.lower():
        score += 1.0
        issues.append("No unsubscribe option found")
    
    # Check for poor formatting indicators
    if body:
        # Too many line breaks
        line_breaks = body.count('\n\n\n')
        if line_breaks > 3:
            score += 0.5
            issues.append("Poor formatting: excessive line breaks")
        
        # Very long lines
        lines = body.split('\n')
        long_lines = [line for line in lines if len(line) > 200]
        if len(long_lines) > 2:
            score += 0.5
            issues.append("Poor formatting: very long lines")
    
    return {'score': score, 'issues': issues}

def generate_recommendations(analysis: Dict) -> List[str]:
    """Generate recommendations based on spam analysis"""
    recommendations = []
    score = analysis['score']
    issues = analysis['issues']
    
    if score > 7.0:
        recommendations.append("HIGH RISK: Significantly revise content to reduce spam score")
    elif score > 5.0:
        recommendations.append("MEDIUM RISK: Review and modify flagged content")
    elif score > 3.0:
        recommendations.append("LOW RISK: Consider minor adjustments to improve deliverability")
    
    # Specific recommendations based on issues
    if any('High-risk spam word' in issue for issue in issues):
        recommendations.append("Remove or replace high-risk spam words")
    
    if any('Excessive capitalization' in issue for issue in issues):
        recommendations.append("Reduce use of ALL CAPS text")
    
    if any('Excessive punctuation' in issue for issue in issues):
        recommendations.append("Reduce excessive punctuation marks (!!!, ???)")
    
    if any('Suspicious links' in issue for issue in issues):
        recommendations.append("Use HTTPS links and avoid URL shorteners")
    
    if any('No unsubscribe' in issue for issue in issues):
        recommendations.append("Add clear unsubscribe instructions")
    
    if any('Subject line too long' in issue for issue in issues):
        recommendations.append("Shorten subject line to under 50 characters for better mobile display")
    
    if any('Poor formatting' in issue for issue in issues):
        recommendations.append("Improve email formatting and structure")
    
    # General recommendations
    if score > 2.0:
        recommendations.extend([
            "Focus on providing value rather than promotional language",
            "Use personalization to improve engagement",
            "Test email with small group before full send",
            "Consider A/B testing different subject lines"
        ])
    
    return recommendations

def get_spam_score_description(score: float) -> str:
    """Get human-readable description of spam score"""
    if score >= 8.0:
        return "Very High Risk - Likely to be blocked"
    elif score >= 6.0:
        return "High Risk - May be filtered as spam"
    elif score >= 4.0:
        return "Medium Risk - Some deliverability issues"
    elif score >= 2.0:
        return "Low Risk - Minor concerns"
    else:
        return "Very Low Risk - Good deliverability expected"

def check_email_deliverability(sender_email: str, recipient_email: str, subject: str, body: str) -> Dict:
    """Comprehensive email deliverability check"""
    result = {
        'overall_score': 0.0,
        'deliverability_rating': '',
        'spam_analysis': {},
        'technical_checks': {},
        'recommendations': []
    }
    
    # Spam content analysis
    spam_analysis = check_spam_content(subject, body)
    result['spam_analysis'] = spam_analysis
    
    # Technical checks (basic)
    technical_score = 0.0
    technical_issues = []
    
    # Check sender email format
    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', sender_email):
        technical_score += 2.0
        technical_issues.append("Invalid sender email format")
    
    # Check recipient email format
    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', recipient_email):
        technical_score += 1.0
        technical_issues.append("Invalid recipient email format")
    
    result['technical_checks'] = {
        'score': technical_score,
        'issues': technical_issues
    }
    
    # Calculate overall score
    overall_score = (spam_analysis['score'] + technical_score) / 2
    result['overall_score'] = overall_score
    result['deliverability_rating'] = get_spam_score_description(overall_score)
    
    # Combine recommendations
    result['recommendations'] = spam_analysis['recommendations'] + [
        f"Technical: {issue}" for issue in technical_issues
    ]
    
    return result
