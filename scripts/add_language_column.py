"""Add a `language` column (en/ru/kk) to the evaluation CSV without touching questions or labels.

Heuristic: Kazakh-specific letters -> kk; other Cyrillic -> ru; otherwise en.
Kazakh sentences with no Kazakh-specific letter are labelled ru by this rule, so the
printed counts are compared with the manually reviewed counts (60/30/18) and any
difference must be fixed by hand in the CSV.
"""

import csv
import re
import sys
from collections import Counter
from pathlib import Path

path = Path(sys.argv[1] if len(sys.argv) > 1 else "data/eval/evaluation_questions.csv")
with path.open(encoding="utf-8", newline="") as source:
    rows = list(csv.DictReader(source))


def language(text):
    lowered = text.lower()
    if re.search("[әіңғүұқөһ]", lowered):
        return "kk"
    return "ru" if re.search("[а-яё]", lowered) else "en"


if "language" not in rows[0]:
    for row in rows:
        row["language"] = language(row["question"])
    fields = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
print(dict(Counter(row["language"] for row in rows)), "(manually reviewed: en 60, ru 30, kk 18)")
