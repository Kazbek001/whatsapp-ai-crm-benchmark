"""Plain data types shared by all classifiers."""

from dataclasses import dataclass

from .crm import CASE_REF
from .labels import INTENTS


@dataclass(frozen=True)
class Prediction:
    intent: str
    case_ref: str = ""


class ClassificationError(Exception):
    """A classifier could not produce a valid prediction.

    kind: short machine-readable category (http, json, invalid_intent, invalid_ref).
    raw:  the raw model reply when there is one, so failures can be inspected later.
    """

    def __init__(self, kind: str, message: str = "", raw: str = ""):
        super().__init__(f"{kind}: {message}" if message else kind)
        self.kind = kind
        self.raw = raw


def validate(prediction: Prediction) -> Prediction:
    """Check the contract at both the application and measurement boundaries."""
    if not isinstance(prediction, Prediction):
        raise ClassificationError("schema", "expected Prediction")
    if not isinstance(prediction.intent, str) or prediction.intent not in INTENTS:
        raise ClassificationError("invalid_intent", repr(prediction.intent))
    ref = prediction.case_ref
    if not isinstance(ref, str) or (ref and not CASE_REF.fullmatch(ref)):
        raise ClassificationError("invalid_ref", repr(ref))
    return Prediction(prediction.intent, ref.upper())


def classify_checked(classifier, text: str) -> Prediction:
    if not isinstance(text, str):
        raise TypeError("message must be a string")
    try:
        return validate(classifier.classify(text))
    except ClassificationError:
        raise
    except Exception as exc:
        # Keep unexpected provider exceptions visible in the event log.
        raise ClassificationError("classifier", f"{type(exc).__name__}: {exc}") from exc
