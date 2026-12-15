"""Validate a raw run log and compute query-clustered summaries.

Repeats of one query are not independent (they share the same message), so every
interval resamples query IDs and keeps each query's repetitions together. The same
resampled indices are used for every system, which preserves the pairing.

    python -m benchmark.analyze runs/run.jsonl
"""

import argparse
import json
import math
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from assistant.labels import INTENTS
from assistant.types import ClassificationError, Prediction, validate

from .integrity import verify_sources
from .workload import CONFIG, DATASETS, ROOT, SYSTEMS, design, digest, schedule

BOOTSTRAPS, SEED = CONFIG["bootstraps"], CONFIG["seed"]
EVENT = {
    "phase",
    "repetition",
    "concurrency",
    "query_id",
    "system",
    "language",
    "expected_intent",
    "expected_case_ref",
    "predicted_intent",
    "predicted_case_ref",
    "latency_ms",
    "status",
    "error_type",
    "error_detail",
    "raw_reply",
}


def validate_event(row):
    if not isinstance(row, dict) or set(row) != EVENT:
        raise ValueError("Unexpected event fields")
    ms = row["latency_ms"]
    if row["error_type"] in ("synchronization", "worker"):
        if ms is not None:
            raise ValueError("Unmeasured worker failure must have null duration")
    elif type(ms) not in (float, int) or not math.isfinite(ms) or ms <= 0:
        raise ValueError("Invalid duration")
    if any(type(row[k]) is not int for k in ("repetition", "concurrency")):
        raise ValueError("Invalid request indices")
    diagnostics = [row[k] for k in ("error_type", "error_detail", "raw_reply")]
    prediction = Prediction(row["predicted_intent"], row["predicted_case_ref"])
    if row["status"] == "ok":
        try:
            valid = validate(prediction)
        except ClassificationError as exc:
            raise ValueError(str(exc)) from exc
        if valid != prediction or diagnostics != [None] * 3:
            raise ValueError("Inconsistent successful response")
    elif row["status"] == "error":
        if (
            prediction != Prediction(None, None)
            or not all(isinstance(v, str) for v in diagnostics)
            or not all(diagnostics[:2])
        ):
            raise ValueError("Inconsistent error event")
    else:
        raise ValueError("Unknown status")


def load_evaluation(path, *, strict_source=True):
    path = Path(path)
    sidecar = path.with_suffix(".metadata.json")
    if not sidecar.is_file():
        raise ValueError(f"Missing capture metadata: {sidecar}")
    meta = json.loads(sidecar.read_text(encoding="utf-8"))
    if not isinstance(meta, dict) or meta.get("schema_version") not in (2, 3):
        raise ValueError("Unsupported metadata. Analyze original v1 captures with src/process_data.py")
    systems = tuple(meta.get("systems", []))
    dataset = "historical" if meta["schema_version"] == 2 else meta.get("dataset_key")
    if systems not in (SYSTEMS, SYSTEMS[:2]) or dataset not in DATASETS:
        raise ValueError("Unknown run design")
    name = DATASETS[dataset]
    hashes = meta.get("sha256")
    if (
        not isinstance(hashes, dict)
        or meta.get("config") != dict(CONFIG, dataset=name)
        or meta.get("log_sha256") != digest(path)
        or hashes.get(name) != digest(ROOT / name)
        or meta.get("load_ids") != [q["query_id"] for q in design(dataset)[1]]
    ):
        raise ValueError("Log, dataset or design differs from the capture")
    verify_sources(hashes, name, strict=strict_source)
    expected = (
        (c, rep, system, q) for c, rep, system, batch in schedule(systems, dataset) for q in batch
    )
    rows = []
    with path.open(encoding="utf-8") as file:
        for line, (level, rep, name, query) in zip(file, expected, strict=True):
            row = json.loads(line)
            validate_event(row)
            truth = {k: v for k, v in query.items() if k != "question"}
            truth.update(
                system=name, phase="evaluation" if rep else "warmup", repetition=rep, concurrency=level
            )
            if any(row[k] != v for k, v in truth.items()):
                raise ValueError(f"Unexpected request or truth at row {len(rows) + 1}")
            rows.append(row)
    raw = pd.DataFrame(rows)
    data = raw.loc[raw["phase"].eq("evaluation")].copy()
    data["success"] = data["status"].eq("ok")
    data["correct"] = data["success"] & data["predicted_intent"].eq(data["expected_intent"])
    data["has_reference"] = data["expected_case_ref"].fillna("").ne("")
    data["crm_correct"] = (
        data["success"]
        & data["has_reference"]
        & data["predicted_case_ref"].eq(data["expected_case_ref"])
    )
    data.attrs["dataset"] = dataset
    return raw, data


def interval(samples):
    finite = np.asarray(samples, dtype=float)
    finite = finite[np.isfinite(finite)]
    return tuple(np.percentile(finite, [2.5, 97.5])) if len(finite) else (np.nan, np.nan)


def bootstrap_indices(size):
    return np.random.default_rng(SEED).integers(0, size, (BOOTSTRAPS, size))


def latency_summary(group):
    ok = group.loc[group["success"], "latency_ms"]
    grid = (
        group.assign(t=group["latency_ms"].where(group["success"]))
        .pivot(index="query_id", columns="repetition", values="t")
        .to_numpy()
    )
    medians = [
        np.median(row[np.isfinite(row)]) if np.isfinite(row).any() else np.nan
        for row in grid[bootstrap_indices(len(grid))]
    ]
    low, high = interval(medians)
    return {
        "mean_ms": ok.mean(),
        "sd_ms": ok.std(ddof=1),
        "median_ms": ok.median(),
        "p25_ms": ok.quantile(0.25),
        "p75_ms": ok.quantile(0.75),
        "median_ci_low_ms": low,
        "median_ci_high_ms": high,
        "p95_ms": ok.quantile(0.95),
        "p99_ms": ok.quantile(0.99),
    }


def summarize(evaluation):
    """One row per (scope, concurrency, system)."""
    subset_ids = evaluation.loc[evaluation["concurrency"].gt(1), "query_id"].unique()
    scopes = {
        "primary": evaluation.loc[evaluation["concurrency"].eq(1)],
        "matched_load": evaluation.loc[evaluation["query_id"].isin(subset_ids)],
    }
    rows = []
    for scope, data in scopes.items():
        for (level, system), group in data.groupby(["concurrency", "system"]):
            per_query = group.groupby("query_id")["correct"].mean().to_numpy()
            low, high = interval(100 * per_query[bootstrap_indices(len(per_query))].mean(axis=1))
            eligible = group.loc[group["has_reference"]]
            no_ref = group.loc[~group["has_reference"] & group["success"]]
            rows.append(
                {
                    "scope": scope,
                    "concurrency": level,
                    "system": system,
                    "queries": group["query_id"].nunique(),
                    "requests": len(group),
                    "correct": int(group["correct"].sum()),
                    "successes": int(group["success"].sum()),
                    "errors": int((~group["success"]).sum()),
                    "error_rate_pct": 100 * (~group["success"]).mean(),
                    "accuracy_pct": 100 * group["correct"].mean(),
                    "accuracy_ci_low_pct": low,
                    "accuracy_ci_high_pct": high,
                    "crm_required": len(eligible),
                    "crm_correct": int(eligible["crm_correct"].sum()),
                    "crm_completeness_pct": 100 * eligible["crm_correct"].mean(),
                    "crm_false_positives": int(no_ref["predicted_case_ref"].fillna("").ne("").sum()),
                    **latency_summary(group),
                }
            )
    return pd.DataFrame(rows)


def paired_accuracy(evaluation, a="llm", b="rules_v2"):
    """Accuracy difference a - b on concurrency 1, with a query-cluster bootstrap CI.

    McNemar is run on repetition 1 only (one row per query) so repeats are not counted
    as independent pairs. Both one-sided (a better than b) and two-sided p are returned.
    """
    primary = evaluation.loc[evaluation["concurrency"].eq(1)]
    paired = primary.loc[primary.system.isin([a, b])]
    keys = ["query_id", "repetition"]
    if (
        a == b
        or set(paired.system) != {a, b}
        or paired.duplicated(keys + ["system"]).any()
        or not paired.groupby(keys).size().eq(2).all()
        or not paired.groupby(["query_id", "system"]).size().eq(CONFIG["repetitions"]).all()
        or set(paired.repetition) != set(range(1, CONFIG["repetitions"] + 1))
    ):
        raise ValueError("Unpaired or incomplete observations")
    per_query = primary.groupby(["query_id", "system"])["correct"].mean().unstack()
    delta = 100 * (per_query[a] - per_query[b]).to_numpy()
    low, high = interval(delta[bootstrap_indices(len(delta))].mean(axis=1))
    first = (
        primary.loc[primary["repetition"].eq(1)]
        .pivot(index="query_id", columns="system", values="correct")
        .astype(bool)
    )
    a_only = int((first[a] & ~first[b]).sum())
    b_only = int((first[b] & ~first[a]).sum())
    n = a_only + b_only
    return {
        "a": a,
        "b": b,
        "queries": len(delta),
        "delta_pp": delta.mean(),
        "ci_low_pp": low,
        "ci_high_pp": high,
        "a_only": a_only,
        "b_only": b_only,
        "p_one_sided_a_better": binomtest(a_only, n, 0.5, alternative="greater").pvalue if n else 1.0,
        "p_two_sided": binomtest(a_only, n, 0.5).pvalue if n else 1.0,
    }


def breakdowns(evaluation):
    """Correct attempts per intent and per language (concurrency 1)."""
    primary = evaluation.loc[evaluation["concurrency"].eq(1)]
    by_intent = primary.groupby(["expected_intent", "system"])["correct"].agg(["sum", "count"])
    by_lang = (
        primary.groupby(["language", "system"])["correct"].agg(["sum", "count"])
        if "language" in primary and primary["language"].ne("").any()
        else None
    )
    return by_intent, by_lang


def confusion(evaluation, system):
    primary = evaluation.loc[evaluation["concurrency"].eq(1) & evaluation["system"].eq(system)]
    labels = [*INTENTS, "ERROR"]
    predicted = primary["predicted_intent"].where(primary["success"], "ERROR")
    table = pd.crosstab(primary["expected_intent"], predicted).reindex(
        index=INTENTS, columns=labels, fill_value=0
    )
    table.index.name = "true \\ predicted"
    return table


def errors_table(evaluation):
    failed = evaluation.loc[~evaluation["success"]]
    if failed.empty:
        return pd.DataFrame(columns=["system", "error_type", "count"])
    return failed.groupby(["system", "error_type"]).size().rename("count").reset_index()


def comparisons(evaluation):
    systems = [s for s in SYSTEMS if s in set(evaluation.system)]
    pairs = pd.DataFrame([paired_accuracy(evaluation, a, b) for b, a in combinations(systems, 2)])
    ordered = pairs.p_two_sided.sort_values()
    pairs["p_two_sided_holm"] = (ordered * np.arange(len(ordered), 0, -1)).cummax().clip(upper=1)
    return pairs


def export(log, out, *, strict_source=True):
    _, evaluation = load_evaluation(log, strict_source=strict_source)
    out.mkdir(parents=True, exist_ok=True)
    summary = summarize(evaluation)
    summary.to_csv(out / "metrics_summary.csv", index=False)
    pairs = comparisons(evaluation)
    pairs.to_csv(out / "paired_comparisons.csv", index=False)
    for field, table in zip(("intent", "language"), breakdowns(evaluation)):
        table["accuracy_pct"] = 100 * table["sum"] / table["count"]
        table.to_csv(out / f"accuracy_by_{field}.csv")
    for system in evaluation.system.unique():
        confusion(evaluation, system).to_csv(out / f"confusion_{system}.csv")
    messages = {q["query_id"]: q["question"] for q in design(evaluation.attrs["dataset"])[0]}
    misses = evaluation.loc[~evaluation.correct].copy()
    misses["question"] = misses.query_id.map(messages)
    misses.to_csv(out / "misclassifications.csv", index=False)
    primary = evaluation.loc[evaluation.concurrency.eq(1) & evaluation.repetition.eq(1)].copy()
    primary["question"] = primary.query_id.map(messages)
    primary.to_csv(out / "first_predictions.csv", index=False)
    errors_table(evaluation).to_csv(out / "errors.csv", index=False)
    print(summary[summary.scope.eq("primary")].to_string(index=False))
    print(pairs.to_string(index=False))


def cli_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("log", type=Path)
    parser.add_argument("--out", type=Path, help="Output directory for this analysis")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--strict-source",
        dest="strict",
        action="store_true",
        default=True,
        help="Require exact source and prompt identity (default)",
    )
    mode.add_argument(
        "--archive",
        dest="strict",
        action="store_false",
        help="Warn on source differences. Data and log checks remain mandatory.",
    )
    args = parser.parse_args()
    if args.out is None:
        args.out = (
            args.log.with_suffix("") if args.strict else ROOT / "runs" / ("archive-" + args.log.stem)
        )
    return args


if __name__ == "__main__":
    args = cli_args()
    export(args.log, args.out / "tables", strict_source=args.strict)
