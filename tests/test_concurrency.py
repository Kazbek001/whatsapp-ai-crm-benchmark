"""Exercise synchronization with real threads. All waits have finite deadlines."""

import io
import json
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch

from assistant.rules import MultilingualRules
from benchmark import analyze, run


class BarrierTests(unittest.TestCase):
    def setUp(self):
        self.queries = run.design("holdout")[0][:4]
        self.clf = MultilingualRules()

    def measure(self, barrier):
        return run.measure(self.clf, self.queries[0], "rules_v2", "evaluation", 2, 1, barrier)

    def assertFailure(self, row, kind):
        analyze.validate_event(row)
        self.assertEqual((row["status"], row["error_type"]), ("error", kind))
        self.assertIsNone(row["predicted_intent"])
        self.assertIsNone(row["predicted_case_ref"])
        if kind in ("synchronization", "worker"):
            self.assertIsNone(row["latency_ms"])
        else:
            self.assertGreater(row["latency_ms"], 0)

    def batch(self, classifier, reject=False):
        buffer = io.StringIO()
        started = time.monotonic()
        with (
            patch.object(run, "BARRIER_TIMEOUT", 2),
            ThreadPoolExecutor(4, thread_name_prefix="audit-worker") as pool,
        ):
            if reject:
                original = pool.submit

                def submit(function, classifier, query, *args):
                    if query == self.queries[-1]:
                        raise RuntimeError("submission rejected")
                    return original(function, classifier, query, *args)

                pool.submit = submit
            run.run_system(pool, classifier, self.queries, "rules_v2", "evaluation", 4, 2, buffer)
        self.assertLess(time.monotonic() - started, 1.9)
        self.assertFalse(any(t.name.startswith("audit-worker") for t in threading.enumerate()))
        rows = [json.loads(line) for line in buffer.getvalue().splitlines()]
        self.assertEqual([r["query_id"] for r in rows], [q["query_id"] for q in self.queries])
        for r in rows:
            analyze.validate_event(r)
            self.assertEqual(
                (r["system"], r["phase"], r["concurrency"], r["repetition"]),
                ("rules_v2", "evaluation", 4, 2),
            )
        return rows

    def test_normal_workers(self):
        self.assertEqual([r["status"] for r in self.batch(self.clf)], ["ok"] * 4)

    def test_timeout_without_peer(self):
        barrier = threading.Barrier(2)
        with patch.object(run, "BARRIER_TIMEOUT", 0.02):
            row = self.measure(barrier)
        self.assertFailure(row, "synchronization")
        self.assertTrue(barrier.broken)
        self.assertIn("timeout", row["error_detail"])

    def test_explicit_timeout_exception(self):
        barrier = Mock()
        barrier.wait.side_effect = TimeoutError()
        self.assertFailure(self.measure(barrier), "synchronization")
        barrier.abort.assert_called_once()

    def test_already_broken(self):
        barrier = threading.Barrier(2)
        barrier.abort()
        self.assertFailure(self.measure(barrier), "synchronization")

    def test_last_worker_dies_before_barrier(self):
        original = run.measure

        def fail_late(classifier, query, *args):
            if query == self.queries[-1]:
                raise RuntimeError("before wait")
            return original(classifier, query, *args)

        with patch.object(run, "measure", fail_late):
            rows = self.batch(self.clf)
        for row in rows[:-1]:
            self.assertFailure(row, "synchronization")
        self.assertFailure(rows[-1], "worker")
        self.assertIn("before wait", rows[-1]["error_detail"])

    def test_submission_failure_releases_peers(self):
        rows = self.batch(self.clf, reject=True)
        self.assertFailure(rows[-1], "worker")
        for row in rows[:-1]:
            self.assertFailure(row, "synchronization")

    def test_classifier_exception_does_not_break_other_calls(self):
        def classify(text):
            if text == self.queries[1]["question"]:
                raise ArithmeticError("after wait")
            return self.clf.classify(text)

        rows = self.batch(Mock(classify=classify))
        self.assertFailure(rows[1], "classifier")
        self.assertIn("ArithmeticError", rows[1]["error_detail"])
        self.assertEqual(sum(r["status"] == "ok" for r in rows), 3)
