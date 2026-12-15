"""The assistant: classify a message, find a case reference, choose a reply."""

from dataclasses import dataclass

from .crm import extract_case_ref
from .labels import REPLIES
from .rules import MultilingualRules
from .types import ClassificationError, classify_checked


@dataclass(frozen=True)
class Reply:
    intent: str
    case_ref: str
    text: str
    source: str  # "primary" or "fallback_rules"
    error: str = ""  # why the primary classifier was not used, if it was not


class Assistant:
    """Recover from primary failures. Propagate failures of the recovery classifier.

    The case reference is always taken from the message text by regular expression
    independently of the classifier, so a model mistake cannot
    attach a reference that the customer did not write.
    """

    def __init__(self, primary=None, fallback=None):
        self.fallback = fallback or MultilingualRules()
        self.primary = primary or self.fallback

    def handle(self, text: str) -> Reply:
        error = ""
        source = "primary"
        try:
            prediction = classify_checked(self.primary, text)
        except ClassificationError as exc:
            prediction = classify_checked(self.fallback, text)
            source, error = "fallback_rules", str(exc)
        case_ref = extract_case_ref(text)
        return Reply(prediction.intent, case_ref, REPLIES[prediction.intent], source, error)
