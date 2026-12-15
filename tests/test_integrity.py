import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assistant.rules import LegacyRules, MultilingualRules
from benchmark import analyze, run
from benchmark.integrity import verify_sources
from benchmark.workload import ROOT, digest


class IntegrityTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.script = self.root / "assistant/rules.py"
        self.script.parent.mkdir()
        for name in ["assistant/rules.py", "config.json", "docs/prompt.txt"]:
            file = self.root / name
            file.parent.mkdir(exist_ok=True)
            file.write_text("original")
        self.saved = {
            k: digest(self.root / k) for k in ("assistant/rules.py", "config.json", "docs/prompt.txt")
        }

    def check_sources(self, strict=True):
        return verify_sources(self.saved, "data.csv", strict, self.root)

    def test_match(self):
        self.assertEqual(self.check_sources(), [])

    def test_modified_source(self):
        self.script.write_text("changed")
        with self.assertRaisesRegex(ValueError, "modified file assistant/rules.py"):
            self.check_sources()
        with self.assertWarnsRegex(RuntimeWarning, "modified file assistant/rules.py"):
            self.assertEqual(len(self.check_sources(False)), 1)

    def test_missing_file(self):
        self.script.unlink()
        with self.assertRaisesRegex(ValueError, "missing.*rules.py"):
            self.check_sources()

    def test_missing_hash_and_changed_prompt(self):
        del self.saved["assistant/rules.py"]
        (self.root / "docs/prompt.txt").write_text("new prompt")
        with self.assertRaisesRegex(ValueError, "unrecorded.*rules.py.*modified.*prompt.txt"):
            self.check_sources()

    def test_missing_sidecar(self):
        for strict in (True, False):
            with self.assertRaisesRegex(ValueError, "Missing capture metadata"):
                analyze.load_evaluation(self.root / "run.jsonl", strict_source=strict)

    def test_archived_v2(self):
        log = ROOT / "reports/v2/offline.jsonl"
        with self.assertRaisesRegex(ValueError, "source mismatch"):
            analyze.load_evaluation(log)
        with self.assertWarnsRegex(RuntimeWarning, "Archived analysis"):
            raw, data = analyze.load_evaluation(log, strict_source=False)
        self.assertEqual((len(raw), len(data)), (960, 936))

    def test_v1_requires_separate_method(self):
        with self.assertRaisesRegex(ValueError, "src/process_data.py"):
            analyze.load_evaluation(ROOT / "data/raw/test_run.jsonl", strict_source=False)

    def test_archive_still_requires_valid_log_and_dataset(self):
        log = self.root / "test.jsonl"
        run.collect(log, {"rules_v1": LegacyRules(), "rules_v2": MultilingualRules()}, dataset="holdout")
        meta = log.with_suffix(".metadata.json")
        info = json.loads(meta.read_text())
        _, data = analyze.load_evaluation(log)
        self.assertEqual(len(data), 720)
        for key in ["log_sha256", "dataset", "design"]:
            modified = json.loads(meta.read_text())
            if key == "dataset":
                modified["sha256"][info["config"]["dataset"]] = "invalid"
            elif key == "design":
                modified["load_ids"].reverse()
            else:
                modified[key] = "invalid"
            meta.write_text(json.dumps(modified))
            with self.assertRaisesRegex(ValueError, "Log, dataset"):
                analyze.load_evaluation(log, strict_source=False)
            meta.write_text(json.dumps(info))

    def test_sync_failure_survives_roundtrip(self):
        log = self.root / "fault.jsonl"
        with patch.object(run, "BARRIER_TIMEOUT", 0):
            run.collect(
                log, {"rules_v1": LegacyRules(), "rules_v2": MultilingualRules()}, dataset="holdout"
            )
        _, data = analyze.load_evaluation(log)
        failures = data[data.concurrency.gt(1)]
        self.assertEqual(len(failures), 288)
        self.assertTrue(failures.latency_ms.isna().all())
        self.assertFalse(failures.correct.any())
        self.assertTrue(failures.error_type.eq("synchronization").all())
        summary = analyze.summarize(failures)
        self.assertTrue(summary.accuracy_pct.eq(0).all())
        self.assertTrue(summary.error_rate_pct.eq(100).all())
        self.assertTrue(summary.median_ms.isna().all())
