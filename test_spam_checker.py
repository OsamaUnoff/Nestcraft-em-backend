#!/usr/bin/env python3
"""
Test script for spam checker functionality
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

try:
    from app.utils.spam_checker import spam_checker
    
    # Test spam checker
    print("Testing spam checker...")
    
    # Test with spam content
    spam_result = spam_checker.check_spam(
        subject="FREE MONEY!!! ACT NOW!!!",
        content="This is a test campaign with spam indicators. Click here to get FREE money! Limited time offer!",
        from_email="test@example.com",
        from_name="Test Sender"
    )
    
    print("Spam check result:")
    print(f"Score: {spam_result['spam_score']}")
    print(f"Risk Level: {spam_result['risk_level']}")
    print(f"Total Issues: {spam_result['total_issues']}")
    print(f"High Priority Issues: {spam_result['high_priority_issues']}")
    
    print("\nIssues found:")
    for issue in spam_result['issues']:
        print(f"  - {issue['message']} (Severity: {issue['severity']})")
    
    print("\nRecommendations:")
    recommendations = spam_checker.get_recommendations(spam_result['issues'])
    for rec in recommendations:
        print(f"  - {rec}")
    
    print("\nSpam checker test completed successfully!")
    
except Exception as e:
    print(f"Error testing spam checker: {str(e)}")
    import traceback
    traceback.print_exc()
