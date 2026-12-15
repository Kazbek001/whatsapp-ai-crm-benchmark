"""Extract the first standalone ASCII reference. No CRM connection or writes."""

import re

CASE_REF = re.compile(r"\b(?ai:REF[0-9]{4})\b")


def extract_case_ref(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError("message must be a string")
    match = CASE_REF.search(text)
    return match.group().upper() if match else ""
