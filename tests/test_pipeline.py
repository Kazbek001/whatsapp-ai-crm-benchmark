import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from benchmark import analyze, run
from tests import mock_server


class PipelineTest(unittest.TestCase):
    def test_run_then_analyze_end_to_end_with_fake_server(self):
        server = mock_server.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                log = Path(tmp) / "run.jsonl"
                endpoint = f"http://127.0.0.1:{server.server_port}/v1/chat/completions"
                with mock.patch.object(
                    sys,
                    "argv",
                    ["run", "--model-file", "mock.gguf", "--endpoint", endpoint, "--output", str(log)],
                ):
                    with mock.patch.object(
                        run,
                        "verify_server",
                        return_value={"mock": True, "slots": 4, "build_info": "b6500-test"},
                    ):
                        run.main()
                raw, evaluation = analyze.load_evaluation(log)
                self.assertEqual((len(raw), len(evaluation)), (1440, 1404))
                self.assertFalse(evaluation.loc[~evaluation.success, "correct"].any())
                self.assertEqual(len(analyze.comparisons(evaluation)), 3)
                summary = analyze.summarize(evaluation)
                self.assertEqual(set(summary.system), set(analyze.SYSTEMS))
                self.assertTrue(
                    (summary[summary.system.eq("llm")].errors > 0).any()
                )  # invalid replies are logged
                pair = analyze.paired_accuracy(evaluation, "rules_v2", "rules_v1")
                self.assertGreater(pair["delta_pp"], 0)
                self.assertEqual(len(analyze.confusion(evaluation, "llm").columns), 7)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
