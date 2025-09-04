"""
Intent Detection Module

This module handles intent detection for user inputs by matching keywords.

Author: Daniel Oliver
Date: 09-02-2025
""" 

def detect_intent(text: str) -> str:
    t = text.lower()
    
    if any(w in t for w in ["show me", "find", "search for", "looking for", "products",]):
        print('product search')
        return "product_reco"
    
    if any(w in t for w in ["refer", "referral", "invite", "bonus", "giveback", "policy", "terms"]):
        print('policy')
        return "kg_policy"
        
    if any(w in t for w in ["best", "under $", "price", "cheapest"]):
        return "product_reco"
        
    print('smalltalk')
    return "smalltalk"
