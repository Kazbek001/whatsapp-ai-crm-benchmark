"""Cross-check archived and final captures without the benchmark analysis functions.

Use the standard library for aggregation and exact tests. NumPy only supplies the
same PCG64 draws, so percentile endpoints can be checked against the published ones.
"""

import csv
import hashlib
import json
import math
import statistics as st
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "reports/v2"


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file, strict=True))


def check(value, expected):
    if value != expected:
        raise ValueError(f"Observed {value!r}, expected {expected!r}")


def close(x, y):
    if not math.isclose(float(x), float(y), abs_tol=1e-10):
        raise ValueError(f"{x} differs from {y}")


def correct(row):
    return row["status"] == "ok" and row["predicted_intent"] == row["expected_intent"]


def bounds(samples):
    quantiles = st.quantiles(samples, n=40, method="inclusive")
    return quantiles[0], quantiles[-1]


def verify(log, summary, a, b, n, dataset="data/eval/evaluation_questions.csv"):
    """Verify all cells and one paired contrast using raw event identities."""
    events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    check(len(events), n)
    rows = [r for r in events if r["phase"] == "evaluation"]
    check(len(rows), n - 4 * len({(r["system"], r["concurrency"]) for r in rows}))
    matched = {r["query_id"] for r in rows if r["concurrency"] == 2}
    check(len(matched), 24)
    indexed = {(r["system"], r["concurrency"], r["query_id"], r["repetition"]): r for r in rows}
    check(len(indexed), len(rows))
    truth = {r["query_id"]: r for r in read_csv(ROOT / dataset)}
    for row in rows:
        for field in ("expected_intent", "expected_case_ref"):
            check(row[field], truth[row["query_id"]][field])
    cells = read_csv(summary)
    systems = {r["system"] for r in rows}
    expected_cells = {("primary", 1, system) for system in systems}
    expected_cells.update(("matched_load", r["concurrency"], r["system"]) for r in rows)
    check(len(cells), len(expected_cells))
    check({(m["scope"], int(m["concurrency"]), m["system"]) for m in cells}, expected_cells)
    for m in cells:
        ids = sorted(truth if m["scope"] == "primary" else matched)
        clusters = [[indexed[m["system"], int(m["concurrency"]), q, r] for r in (1, 2, 3)] for q in ids]
        attempts = [row for cluster in clusters for row in cluster]
        ok = [r for r in attempts if r["status"] == "ok"]
        times = [r["latency_ms"] for r in ok]
        q = st.quantiles(times, n=100, method="inclusive")
        required = [r for r in attempts if r["expected_case_ref"]]
        hit = sum(
            r["status"] == "ok" and r["predicted_case_ref"] == r["expected_case_ref"] for r in required
        )
        metrics = dict(
            queries=len(ids),
            requests=len(attempts),
            errors=len(attempts) - len(ok),
            error_rate_pct=100 * (1 - len(ok) / len(attempts)),
            accuracy_pct=100 * sum(map(correct, attempts)) / len(attempts),
            mean_ms=st.mean(times),
            sd_ms=st.stdev(times),
            median_ms=st.median(times),
            p25_ms=q[24],
            p75_ms=q[74],
            p95_ms=q[94],
            p99_ms=q[98],
            crm_required=len(required),
            crm_correct=hit,
            crm_false_positives=sum(
                bool(r["predicted_case_ref"]) and not r["expected_case_ref"] for r in ok
            ),
        )
        if required:
            metrics["crm_completeness_pct"] = 100 * hit / len(required)
        else:
            check(m["crm_completeness_pct"], "")
        draws = np.random.default_rng(42).choice(len(ids), size=(2000, len(ids))).tolist()
        hits = [sum(map(correct, c)) for c in clusters]
        successes = [[r["latency_ms"] for r in c if r["status"] == "ok"] for c in clusters]
        metrics["accuracy_ci_low_pct"], metrics["accuracy_ci_high_pct"] = bounds(
            [100 * sum(hits[i] for i in d) / len(attempts) for d in draws]
        )
        metrics["median_ci_low_ms"], metrics["median_ci_high_ms"] = bounds(
            [st.median(x for i in d for x in successes[i]) for d in draws]
        )
        if "correct" in m:
            check(int(m["correct"]), sum(map(correct, attempts)))
            check(int(m["successes"]), len(ok))
        for key, value in metrics.items():
            close(value, m[key])
    if a is None:
        return
    verify_pair(indexed, truth, a, b, summary.parent, log.name)


def verify_pair(indexed, truth, a, b, directory, filename):
    denominator = 3 * len(truth)
    deltas = []
    wins = defaultdict(int)
    for qid in sorted(truth):
        diff = [
            int(correct(indexed[a, 1, qid, i])) - int(correct(indexed[b, 1, qid, i])) for i in (1, 2, 3)
        ]
        wins[diff[0]] += 1
        deltas.append(sum(diff))
    draws = np.random.default_rng(42).choice(deltas, size=(2000, len(truth))).tolist()
    low, high = bounds([100 * sum(d) / denominator for d in draws])
    discordant = wins[1] + wins[-1]
    p = sum(math.comb(discordant, i) for i in range(wins[1], discordant + 1)) / 2**discordant
    lower = sum(math.comb(discordant, i) for i in range(wins[1] + 1)) / 2**discordant
    two_sided = min(1, 2 * min(p, lower))
    result = [100 * sum(deltas) / denominator, low, high, wins[1], wins[-1], p]
    if b == "rule_based":
        check(
            sum(r["predicted_intent"] == "fallback" and r["system"] == b for r in indexed.values()), 390
        )
        expected = [200 / 9, 25 / 3, 950 / 27, 42, 18, 0.001335218141403533]
    else:
        pair = next(
            m for m in read_csv(directory / "paired_comparisons.csv") if (m["a"], m["b"]) == (a, b)
        )
        check(int(pair["queries"]), len(truth))
        expected = [
            pair[k]
            for k in ("delta_pp", "ci_low_pp", "ci_high_pp", "a_only", "b_only", "p_one_sided_a_better")
        ]
        close(pair["p_two_sided"], two_sided)
    for x, y in zip(result, expected, strict=True):
        close(x, y)
    print(filename, a, "minus", b, "verified", result)
    return two_sided


def verify_final(log):
    directory = log.with_suffix("") / "tables"
    events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    info = json.loads(log.with_suffix(".metadata.json").read_text())
    check(hashlib.sha256(log.read_bytes()).hexdigest(), info["log_sha256"])
    systems = info["systems"]
    count = 372 * len(systems)
    name = "data/holdout/questions.csv"
    verify(log, directory / "metrics_summary.csv", None, None, count, name)
    truth = {r["query_id"]: r for r in read_csv(ROOT / name)}
    rows = [r for r in events if r["phase"] == "evaluation"]
    indexed = {(r["system"], r["concurrency"], r["query_id"], r["repetition"]): r for r in rows}
    pairs = read_csv(directory / "paired_comparisons.csv")
    check(len(pairs), len(systems) * (len(systems) - 1) // 2)
    check(
        {(p["a"], p["b"]) for p in pairs}, {(s, t) for i, s in enumerate(systems) for t in systems[:i]}
    )
    ordered = []
    for pair in pairs:
        p = verify_pair(indexed, truth, pair["a"], pair["b"], directory, log.name)
        ordered.append((p, float(pair["p_two_sided_holm"])))
    adjusted = 0
    for i, (p, reported) in enumerate(sorted(ordered)):
        adjusted = max(adjusted, min(1, p * (len(pairs) - i)))
        close(reported, adjusted)
    check(len(read_csv(directory / "misclassifications.csv")), sum(not correct(r) for r in rows))
    for key in ["expected_intent", "language"]:
        table = read_csv(directory / ("accuracy_by_" + key.removeprefix("expected_") + ".csv"))
        for cell in table:
            group = [
                r
                for r in rows
                if r["concurrency"] == 1 and r[key] == cell[key] and r["system"] == cell["system"]
            ]
            check(len(group), int(cell["count"]))
            check(sum(map(correct, group)), int(cell["sum"]))
    for system in systems:
        for line in read_csv(directory / f"confusion_{system}.csv"):
            first, *columns = line.keys()
            group = [
                r
                for r in rows
                if r["concurrency"] == 1
                and r["system"] == system
                and r["expected_intent"] == line[first]
            ]
            for column in columns:
                check(
                    int(line[column]), sum((r["predicted_intent"] or "ERROR") == column for r in group)
                )


if __name__ == "__main__":
    archive = ROOT / "data/raw/test_run.jsonl"
    check(
        hashlib.sha256(archive.read_bytes()).hexdigest(),
        "42eceff0cdf79cb0a9659f9fdd3f17afa22ec3a14a81a652ae4407f2feeb521c",
    )
    verify(archive, ROOT / "data/processed/metrics_summary.csv", "llm", "rule_based", 808)
    verify(V2 / "offline.jsonl", V2 / "offline/tables/metrics_summary.csv", "rules_v2", "rules_v1", 960)
    for capture in ["paired", "offline"]:
        verify_final(ROOT / f"reports/final/{capture}.jsonl")
