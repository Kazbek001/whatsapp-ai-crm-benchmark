import io
import json
import sys
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from assistant.llm import LlamaCppClassifier
from benchmark import run, workload
from scripts.check_data import check_data


class HoldoutTests(unittest.TestCase):
    def test_data_integrity(self):
        with patch("sys.stdout", new=io.StringIO()):
            self.assertEqual(check_data(), 304)

    def test_strata_and_replay(self):
        primary, subset, _ = workload.design("holdout")
        self.assertEqual(len(primary), 72)
        self.assertEqual(Counter(q["language"] for q in subset), dict(en=8, kk=8, ru=8))
        self.assertEqual(set(Counter(q["expected_intent"] for q in subset).values()), {4})
        selected = {q["query_id"] for q in subset}
        self.assertEqual(len(selected), 24)
        orders = {}
        for level, rep, system, batch in workload.schedule(workload.SYSTEMS, "holdout"):
            if rep == 0:
                continue
            ids = [q["query_id"] for q in batch if q["query_id"] in selected]
            self.assertEqual(len(ids), 24)
            self.assertEqual(orders.setdefault(rep, ids), ids)
            self.assertEqual(len(batch), 72 if level == 1 else 24)
        self.assertEqual(len(orders), 3)

    def test_frozen_digest(self):
        with patch("benchmark.workload.digest", return_value="incorrect"):
            with self.assertRaisesRegex(ValueError, "frozen file"):
                workload.design("holdout")

    @patch("assistant.llm.urlopen")
    def test_request_contract(self, opener):
        raw = json.dumps({"intent": "pricing", "case_ref": ""})
        opener.return_value = io.BytesIO(
            json.dumps({"choices": [{"message": {"content": raw}}]}).encode()
        )
        client = LlamaCppClassifier()
        client.classify("Example")
        payload = json.loads(opener.call_args.args[0].data)
        self.assertEqual((payload["temperature"], payload["seed"], payload["max_tokens"]), (0, 42, 40))
        self.assertEqual(payload["model"], "qwen")
        self.assertTrue(payload["cache_prompt"])
        self.assertEqual(payload["response_format"]["type"], "json_object")
        self.assertEqual(payload["response_format"]["schema"]["required"], ["intent", "case_ref"])
        self.assertEqual(opener.call_args.kwargs["timeout"], 30)
        self.assertEqual(payload["messages"][1], {"role": "user", "content": "Example"})

    def test_wrong_build_or_slots(self):
        with patch.object(sys, "argv", ["run", "--preflight", "--model-file", "test.gguf"]):
            for build, slots in (("b6499-test", 4), ("b6500-test", 2)):
                with patch.object(
                    run, "verify_server", return_value={"slots": slots, "build_info": build}
                ):
                    with self.assertRaisesRegex(ValueError, "b6500"):
                        run.main()

    def test_offline_preflight_never_collects(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "not-written.jsonl"
            with patch.object(
                sys,
                "argv",
                ["run", "--preflight", "--offline", "--dataset", "holdout", "--output", str(output)],
            ):
                with patch("sys.stdout", new=io.StringIO()) as console:
                    run.main()
                    self.assertEqual(json.loads(console.getvalue())["queries"], 72)
            self.assertEqual(list(Path(tmp).iterdir()), [])
