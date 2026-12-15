import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from assistant.labels import INTENTS
from assistant.rules import LegacyRules, MultilingualRules
from benchmark import analyze, run, workload


class DesignTest(unittest.TestCase):
    def test_subset(self):
        queries, subset, _ = workload.design()
        self.assertEqual(len(subset), 24)
        self.assertEqual(len({q["query_id"] for q in subset}), 24)
        self.assertEqual(subset, run.load_queries_subset(queries[::-1], 4))
        self.assertEqual(Counter(q["language"] for q in subset), dict(en=8, ru=8, kk=8))
        self.assertEqual(Counter(q["expected_intent"] for q in subset), dict.fromkeys(INTENTS, 4))
        cells = Counter((q["language"], q["expected_intent"]) for q in subset)
        self.assertEqual(Counter(cells.values()), {1: 12, 2: 6})
        with self.assertRaises(ValueError):
            run.load_queries_subset([q for q in queries if q["language"] != "kk"], 4)

    def test_exact_matching_and_order(self):
        matched = {q["query_id"] for q in workload.design()[1]}
        orders = {}
        for level, rep, system, batch in workload.schedule(workload.SYSTEMS):
            if rep:
                ids = [q["query_id"] for q in batch if q["query_id"] in matched]
                self.assertEqual(len(ids), 24)
                self.assertEqual(ids, orders.setdefault(rep, ids))
                self.assertEqual(len(batch), 108 if level == 1 else 24)
        self.assertEqual(set(orders), {1, 2, 3})

    def test_csv_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "bad.csv"
            for line in (
                "id,question\n",
                "E1,hello,bad,,en\n",
                "E1,hello,sales,,en,extra\n",
                "E1,hello,sales,,en\n" * 2,
                "E1,hello,sales,REF1111,en\n",
            ):
                file.write_text(",".join(workload.FIELDS) + "\n" + line)
                with self.assertRaises(ValueError):
                    workload.read_queries(file)


class CaptureTest(unittest.TestCase):
    def test_offline_contract_and_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "offline.jsonl"
            systems = {"rules_v1": LegacyRules(), "rules_v2": MultilingualRules()}
            run.collect(log, systems)
            with self.assertRaises(FileExistsError):
                run.collect(log, systems)
            raw, data = analyze.load_evaluation(log)
            self.assertEqual((len(raw), len(data)), (960, 936))
            self.assertEqual(data.groupby("concurrency").size().to_dict(), {1: 648, 2: 144, 4: 144})
            self.assertEqual(set(data.phase), {"evaluation"})
            self.assertEqual(set(raw.columns), analyze.EVENT)
            lines = log.read_text().splitlines()
            row = json.loads(lines[0])
            for changes in (
                {"status": "oops"},
                {"predicted_intent": "oops"},
                {"latency_ms": float("nan")},
                {"error_type": "bad"},
                {"latency_ms": 0},
                {"extra": "x"},
                {"status": "error"},
            ):
                with self.assertRaises(ValueError):
                    analyze.validate_event(row | changes)
            meta = log.with_suffix(".metadata.json")
            info = json.loads(meta.read_text())
            for damaged in (
                lines[:-2],
                [lines[1]] + lines[1:],
                [json.dumps(row | {"expected_intent": "fallback"})] + lines[1:],
            ):
                log.write_text("\n".join(damaged) + "\n")
                with self.assertRaises(ValueError):
                    analyze.load_evaluation(log)
                info["log_sha256"] = workload.digest(log)
                meta.write_text(json.dumps(info))
                with self.assertRaises(ValueError):
                    analyze.load_evaluation(log)


class StatisticsTest(unittest.TestCase):
    def test_failure_denominators_and_percentiles(self):
        group = pd.DataFrame(
            dict(
                concurrency=1,
                system="a",
                query_id=list("aaabbb"),
                repetition=[1, 2, 3] * 2,
                latency_ms=[1, 2, 3, 4, 5, 999],
                success=[True] * 5 + [False],
                correct=[True] * 3 + [False] * 3,
                has_reference=[False] * 3 + [True] * 3,
                crm_correct=[False] * 3 + [True, False, False],
                predicted_case_ref=["", "REF1111", "", "REF0000", "", None],
            )
        )
        row = analyze.summarize(group).iloc[0]
        self.assertAlmostEqual(row.error_rate_pct, 100 / 6)
        self.assertEqual(row.accuracy_pct, 50)
        self.assertEqual((row.crm_false_positives, row.crm_required, row.crm_correct), (1, 3, 1))
        self.assertAlmostEqual(row.crm_completeness_pct, 100 / 3)
        for k, val in dict(
            mean_ms=3,
            sd_ms=2.5**0.5,
            median_ms=3,
            p25_ms=2,
            p75_ms=4,
            p95_ms=4.8,
            p99_ms=4.96,
            accuracy_ci_low_pct=0,
            accuracy_ci_high_pct=100,
            median_ci_low_ms=2,
            median_ci_high_ms=4.5,
        ).items():
            self.assertAlmostEqual(row[k], val)
        result = analyze.latency_summary(group.assign(success=False))
        self.assertTrue(all(np.isnan(v) for v in result.values()))

    def test_bootstrap_seed_and_unit(self):
        indices = analyze.bootstrap_indices(5)
        np.testing.assert_array_equal(indices, np.random.default_rng(42).integers(0, 5, (2000, 5)))
        np.testing.assert_allclose(analyze.interval([0, 10, np.nan]), (0.25, 9.75))

    def test_paired_and_exact(self):
        rows = [
            dict(system=s, query_id=i, concurrency=1, repetition=r, correct=(s == "a" and r == 1))
            for s in ("a", "b")
            for i in range(4)
            for r in (1, 2, 3)
        ]
        data = pd.DataFrame(rows)
        pair = analyze.paired_accuracy(data, "a", "b")
        for k in ("delta_pp", "ci_low_pp", "ci_high_pp"):
            self.assertAlmostEqual(pair[k], 100 / 3)
        self.assertEqual((pair["a_only"], pair["b_only"]), (4, 0))
        self.assertEqual((pair["p_one_sided_a_better"], pair["p_two_sided"]), (0.0625, 0.125))
        self.assertEqual(analyze.paired_accuracy(data.assign(correct=True), "a", "b")["p_two_sided"], 1)
        with self.assertRaises(ValueError):
            analyze.paired_accuracy(data.iloc[1:], "a", "b")

    def test_holm_respects_pair_order(self):
        with patch.object(
            analyze, "paired_accuracy", side_effect=[{"p_two_sided": p} for p in (0.04, 0.01, 0.03)]
        ):
            out = analyze.comparisons(pd.DataFrame({"system": workload.SYSTEMS}))
        np.testing.assert_allclose(out.p_two_sided_holm, [0.06, 0.03, 0.06])
