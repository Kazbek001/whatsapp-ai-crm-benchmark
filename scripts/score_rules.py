"""One prediction per query. Run with either the uploaded or revised assistant package."""

import argparse
import csv
from collections import Counter
from pathlib import Path

from assistant.labels import INTENTS
from assistant.rules import LegacyRules, MultilingualRules


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.dataset.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file, strict=True))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            [
                "system",
                "query_id",
                "language",
                "expected_intent",
                "predicted_intent",
                "predicted_case_ref",
                "correct",
            ]
        )
        for classifier in (LegacyRules(), MultilingualRules()):
            name = type(classifier).__name__
            counts = Counter()
            for row in rows:
                prediction = classifier.classify(row["question"])
                correct = prediction.intent == row["expected_intent"]
                counts[row["expected_intent"]] += int(correct)
                writer.writerow(
                    [
                        name,
                        row["query_id"],
                        row["language"],
                        row["expected_intent"],
                        prediction.intent,
                        prediction.case_ref,
                        int(correct),
                    ]
                )
            print(name, sum(counts.values()), "/", len(rows), {k: counts[k] for k in INTENTS})


if __name__ == "__main__":
    main()
