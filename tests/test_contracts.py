import io
import json
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

from assistant import Assistant
from assistant.crm import extract_case_ref
from assistant.llm import LlamaCppClassifier
from assistant.rules import LegacyRules, MultilingualRules
from assistant.types import ClassificationError, Prediction
from benchmark import run
from benchmark.workload import ROOT, read_queries


class RoutingTest(unittest.TestCase):
    def test_every_language_and_intent(self):
        for row in read_queries(ROOT / "data/dev/dev_questions.csv"):
            with self.subTest(id=row["query_id"]):
                self.assertEqual(
                    MultilingualRules().classify(row["question"]),
                    Prediction(row["expected_intent"], row["expected_case_ref"]),
                )

    def test_normalization_conflict_and_negation(self):
        for text, expected in [
            ("", "fallback"),
            (" \t??🤔", "fallback"),
            ("wholesale priceLESS", "fallback"),
            ("Достопримечательность", "fallback"),
            ("ＳＡＬＥＳ!", "sales"),
            ("НЕ   РАБОТАЕТ — payment", "support"),
            ("Сәлем, price?", "pricing"),
            ("I can’t log-in", "support"),
            ("No demo, what are the fees?", "pricing"),
            ("No support", "fallback"),
            ("Не хочу демо, цена?", "pricing"),
            ("Көмек қажет емес", "fallback"),
            ("Does it support Linux?", "information"),
            ("discount or demo", "pricing"),
            ("Сбой оплаты", "support"),
            ("Жұмыс—кестесі", "business_hours"),
            ("ПаРТНЁРСТВО", "sales"),
        ]:
            with self.subTest(text=text):
                self.assertEqual(MultilingualRules().classify(text).intent, expected)

    def test_bad_input(self):
        for fn in (
            Assistant().handle,
            LegacyRules().classify,
            MultilingualRules().classify,
            LlamaCppClassifier().classify,
            extract_case_ref,
        ):
            for message in (None, [], 1, b"hello"):
                with self.assertRaises(TypeError):
                    fn(message)

    def test_crm_boundaries(self):
        for text in (
            "",
            "REF 1234",
            "1234",
            "REF123",
            "REF12345",
            "REF１２３４",
            "REF0000x",
            "xREF1111",
            "ҮREF9999",
            "_REF7777",
            "REF-2345",
        ):
            self.assertEqual(extract_case_ref(text), "")
        self.assertEqual(extract_case_ref("(reF0321), REF4567"), "REF0321")
        self.assertEqual(extract_case_ref("REF1! «ref0000»"), "REF0000")

    def test_unknown_primary_and_secondary(self):
        bad = Mock()
        for value in (None, {}, Prediction("new"), Prediction("sales", None)):
            bad.classify.return_value = value
            result = Assistant(primary=bad).handle("Price?")
            self.assertEqual((result.intent, result.source), ("pricing", "fallback_rules"))
            self.assertTrue(result.error)
            with self.assertRaises(ClassificationError):
                Assistant(primary=bad, fallback=bad).handle("Price?")

    def test_measure_never_substitutes_rules(self):
        bad = Mock()
        bad.classify.side_effect = RuntimeError("worker failed")
        row = run.measure(bad, run.design()[0][0], "llm", "evaluation", 1, 1)
        self.assertEqual((row["status"], row["error_type"]), ("error", "classifier"))
        self.assertIn("worker failed", row["error_detail"])
        self.assertIsNone(row["predicted_intent"])


class ClientTest(unittest.TestCase):
    def test_schema(self):
        for ref in (False, 0, {}, [], None, "REF１２３４", " REF2345"):
            with self.assertRaises(ClassificationError):
                LlamaCppClassifier._parse(json.dumps({"intent": "pricing", "case_ref": ref}))
        for payload in (
            None,
            {},
            "",
            " ",
            "null",
            "[]",
            '{"case_ref":""}',
            '{"intent":"sales","case_ref":"","extra":42}',
            '{"intent":"sales","intent":"pricing","case_ref":""}',
        ):
            with self.assertRaises(ClassificationError):
                LlamaCppClassifier._parse(payload)
        self.assertEqual(
            LlamaCppClassifier._parse('{"intent":"support","case_ref":"ref1234"}'),
            Prediction("support", "REF1234"),
        )

    @patch("assistant.llm.urlopen")
    def test_network_errors(self, urlopen):
        for exc, kind in (
            (HTTPError("local", 503, "unavailable", {}, None), "http"),
            (URLError("down"), "transport"),
            (TimeoutError(), "timeout"),
            (URLError(TimeoutError()), "timeout"),
        ):
            urlopen.side_effect = exc
            with self.assertRaises(ClassificationError) as ctx:
                LlamaCppClassifier(timeout=2).classify("foo")
            self.assertEqual(ctx.exception.kind, kind)
            self.assertEqual(urlopen.call_args.kwargs["timeout"], 2)

    @patch("assistant.llm.urlopen")
    def test_envelope(self, urlopen):
        for body in (
            b"",
            b"{",
            b"null",
            b'{"choices":[]}',
            b'{"choices":[null]}',
            b'{"choices":[{"message":{"content":false}}]}',
            b'{"choices":[{"message":{"content":"{}"},"finish_reason":"length"}]}',
        ):
            urlopen.return_value = io.BytesIO(body)
            with self.assertRaises(ClassificationError):
                LlamaCppClassifier().classify("foo")

    @patch("benchmark.run.urlopen")
    def test_preflight(self, opener):
        path = ROOT / "docs/prompt.txt"
        endpoint = "http://127.0.0.1:8090/v1/chat/completions"
        with self.assertRaises(ValueError):
            run.verify_server(endpoint, path)
        with patch.dict(run.CONFIG, model_sha256=run.digest(path)):
            opener.side_effect = [
                io.BytesIO(b'{"data":[{"id":"other"}]}'),
                io.BytesIO(b'{"data":[{"id":"qwen"}]}'),
                io.BytesIO(json.dumps({"model_path": str(path)}).encode()),
            ]
            with self.assertRaises(ValueError):
                run.verify_server(endpoint, path)
            self.assertEqual(run.verify_server(endpoint, path)["alias"], "qwen")
