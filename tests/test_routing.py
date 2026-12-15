import unittest

from assistant.rules import MultilingualRules
from benchmark.workload import ROOT, read_queries


class DevelopmentTest(unittest.TestCase):
    def test_policy_cases(self):
        clf = MultilingualRules()
        for name in ["routing", "contrast"]:
            for row in read_queries(ROOT / f"data/dev/{name}.csv"):
                with self.subTest(query_id=row["query_id"]):
                    self.assertEqual(clf.classify(row["question"]).intent, row["expected_intent"])

    def test_evidence(self):
        clf = MultilingualRules()
        text = "Don’t contact sales — DATA retention policy?"
        evidence = clf.evidence(text)
        self.assertEqual(evidence["sales"], [])
        self.assertIn(("data retention", 4), evidence["information"])
        self.assertEqual(clf.scores(text), {k: sum(w for _, w in v) for k, v in evidence.items()})
        self.assertEqual(clf.evidence("case Ref1234")["support"][-1], ("REF1234", 5))

    def test_mixed_and_boundary(self):
        clf = MultilingualRules()
        for text, expected in [
            ("сбросить   пароль PLEASE", "support"),
            ("Never contact sales", "fallback"),
            ("Pricewaterhouse somersault", "fallback"),
            ("ҚҰПИЯСӨЗІМДІ ұмыттым", "support"),
            ("No demo — privacy policy", "information"),
        ]:
            with self.subTest(text=text):
                self.assertEqual(clf.classify(text).intent, expected)
