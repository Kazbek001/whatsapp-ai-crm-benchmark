import unittest

from assistant.llm import LlamaCppClassifier
from assistant.service import Assistant
from assistant.types import ClassificationError, Prediction


class Broken:
    def classify(self, text):
        raise ClassificationError("json", "bad output", raw="not json")


class Wrong:
    def classify(self, text):
        return Prediction("pricing", "REF9999")  # a model that invents a reference


class ParseTest(unittest.TestCase):
    def test_valid_reply(self):
        self.assertEqual(
            LlamaCppClassifier._parse('{"intent":"sales","case_ref":""}'), Prediction("sales", "")
        )

    def test_invalid_replies_raise_specific_errors(self):
        for raw, kind in (
            ("oops", "json"),
            ('{"intent":"x","case_ref":""}', "invalid_intent"),
            ('{"intent":"sales","case_ref":"R1"}', "invalid_ref"),
            ('{"intent":"sales"}', "json"),
        ):
            with self.assertRaises(ClassificationError) as ctx:
                LlamaCppClassifier._parse(raw)
            self.assertEqual(ctx.exception.kind, kind)


class AssistantTest(unittest.TestCase):
    def test_falls_back_to_rules_when_model_fails(self):
        reply = Assistant(primary=Broken()).handle("Сколько стоит подключение?")
        self.assertEqual((reply.intent, reply.source), ("pricing", "fallback_rules"))
        self.assertIn("json", reply.error)

    def test_case_reference_comes_from_the_message_not_the_model(self):
        self.assertEqual(Assistant(primary=Wrong()).handle("How much is it?").case_ref, "")
        self.assertEqual(
            Assistant(primary=Wrong()).handle("About REF2222: how much?").case_ref, "REF2222"
        )


if __name__ == "__main__":
    unittest.main()
