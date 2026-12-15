"""Small multilingual customer-service assistant: intent routing + CRM case reference."""

from .labels import INTENTS, REPLIES
from .service import Assistant, Reply

__all__ = ["INTENTS", "REPLIES", "Assistant", "Reply"]
