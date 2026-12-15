"""Run the original stream implementation outside the timed v2 study."""

from assistant.rules import LegacyRules
from benchmark.workload import ROOT, design, read_queries
from src.benchmark import Baseline


def main():
    legacy = LegacyRules()
    rows = design()[0] + read_queries(ROOT / "data/dev/dev_questions.csv")
    with Baseline() as predict:
        for row in rows:
            if predict(row["question"])["intent"] != legacy.classify(row["question"]).intent:
                raise ValueError(row["query_id"])
    print(f"Matched Java and Python legacy intents on {len(rows)} messages")


if __name__ == "__main__":
    main()
