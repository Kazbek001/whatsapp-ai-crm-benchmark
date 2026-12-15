import csv
import json
import unittest
from pathlib import Path

from assistant.crm import extract_case_ref
from assistant.rules import LegacyRules, MultilingualRules

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    with (ROOT / path).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


class LegacyPortTest(unittest.TestCase):
    def test_matches_every_prediction_logged_by_the_original_java_bot(self):
        """The Python port must reproduce the Java baseline exactly (396 logged rows)."""
        questions = {r["query_id"]: r["question"] for r in read("data/eval/evaluation_questions.csv")}
        legacy = LegacyRules()
        rows = [
            json.loads(line)
            for line in (ROOT / "data/raw/test_run.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        rows = [r for r in rows if r["system"] == "rule_based" and r["phase"] == "evaluation"]
        self.assertEqual(len(rows), 396)
        for row in rows:
            self.assertEqual(legacy.classify(questions[row["query_id"]]).intent, row["predicted_intent"])

    def test_original_ten_question_sample_is_solved(self):
        rows = read("data/dev/legacy_10_questions.csv")
        correct = sum(LegacyRules().classify(r["question"]).intent == r["expected_intent"] for r in rows)
        self.assertEqual(correct, 10)


class MultilingualRulesTest(unittest.TestCase):
    def test_dev_set_accuracy(self):
        rows = read("data/dev/dev_questions.csv")
        clf = MultilingualRules()
        correct = sum(clf.classify(r["question"]).intent == r["expected_intent"] for r in rows)
        self.assertGreaterEqual(correct / len(rows), 0.9)

    def test_does_not_confuse_salesforce_with_sales(self):
        self.assertNotEqual(
            MultilingualRules().classify("Can this product connect to Salesforce?").intent, "sales"
        )

    def test_case_reference_is_extracted_only_when_present(self):
        self.assertEqual(extract_case_ref("Please check REF1234 today"), "REF1234")
        self.assertEqual(extract_case_ref("REF12 or XREF1234 are not references"), "")
        self.assertEqual(MultilingualRules().classify("My order REF0001 is late").case_ref, "REF0001")


if __name__ == "__main__":
    unittest.main()
