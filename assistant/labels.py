"""Shared constants: the six intents and the canned reply for each."""

INTENTS = ("pricing", "business_hours", "sales", "information", "support", "fallback")

# Same reply texts as the original Java bot (generateRuleBasedAnswer).
REPLIES = {
    "pricing": "Our pricing depends on the selected service.",
    "business_hours": "Our business hours are available in our company information.",
    "sales": "Please contact our sales manager for more information.",
    "information": "You can request more information from customer service.",
    "support": "Hello! I can help you with our services.",
    "fallback": "Thank you for your message. Please provide more details.",
}
