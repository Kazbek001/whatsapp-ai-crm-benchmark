"""Collect paired request timings for rules_v1, rules_v2 and the local LLM.

All three systems are called in-process through the same `classify(text)` interface,
so the only transport difference left is the HTTP call to the model server.

    python -m benchmark.run --offline
"""

import argparse
import json
import os
import platform
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from importlib.metadata import version
from itertools import groupby
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

from assistant.llm import LlamaCppClassifier
from assistant.rules import LegacyRules, MultilingualRules
from assistant.types import ClassificationError, classify_checked

from .integrity import sources
from .workload import CONFIG, DATASETS, ROOT, design, digest, schedule
from .workload import load_queries_subset as load_queries_subset

BARRIER_TIMEOUT = 30.0


def event(query, system, phase, concurrency, repetition, prediction=None, elapsed_ms=None, failure=None):
    error = detail = raw = None
    if failure is not None:
        error, detail, raw = failure.kind, str(failure), failure.raw
    return {
        "query_id": query["query_id"],
        "language": query.get("language", ""),
        "expected_intent": query["expected_intent"],
        "expected_case_ref": query["expected_case_ref"],
        "system": system,
        "phase": phase,
        "concurrency": concurrency,
        "repetition": repetition,
        "predicted_intent": prediction.intent if prediction else None,
        "predicted_case_ref": prediction.case_ref if prediction else None,
        "latency_ms": elapsed_ms,
        "status": "error" if error else "ok",
        "error_type": error,
        "error_detail": detail,
        "raw_reply": raw,
    }


def measure(classifier, query, system, phase, concurrency, repetition, barrier=None):
    """Only time classification and validation. Unstarted requests have null latency."""
    key = (query, system, phase, concurrency, repetition)
    try:
        if barrier is not None:
            barrier.wait(timeout=BARRIER_TIMEOUT)
    except (threading.BrokenBarrierError, TimeoutError) as exc:
        barrier.abort()
        detail = f"{type(exc).__name__}: aborted or timeout ({BARRIER_TIMEOUT}s)"
        return event(*key, failure=ClassificationError("synchronization", detail))
    started = time.perf_counter_ns()
    try:
        prediction = classify_checked(classifier, query["question"])
    except ClassificationError as exc:
        elapsed = (time.perf_counter_ns() - started) / 1_000_000
        return event(*key, elapsed_ms=elapsed, failure=exc)
    return event(*key, prediction, (time.perf_counter_ns() - started) / 1_000_000)


def _abort_on_failure(future, barrier):
    # Release peers immediately even if the failing future is later in submission order.
    if future.cancelled() or future.exception() is not None:
        barrier.abort()


def run_system(pool, classifier, queries, system, phase, level, repetition, output):
    """Emit one ordered row per scheduled request, including failed submissions."""
    from concurrent.futures import Future
    from functools import partial

    for start in range(0, len(queries), level):
        batch = queries[start : start + level]
        barrier = threading.Barrier(len(batch)) if level > 1 else None
        pending = []
        for query in batch:
            key = (query, system, phase, level, repetition)
            try:
                future = pool.submit(measure, classifier, *key, barrier)
            except Exception as exc:
                future = Future()
                future.set_exception(exc)
            if barrier is not None:
                future.add_done_callback(partial(_abort_on_failure, barrier=barrier))
            pending.append((key, future))
        for key, future in pending:
            try:
                result = future.result()
            except Exception as exc:
                failure = ClassificationError("worker", f"{type(exc).__name__}: {exc}")
                result = event(*key, failure=failure)
            output.write(json.dumps(result, ensure_ascii=False) + "\n")
        output.flush()


def verify_server(endpoint, model_file):
    url = urlsplit(endpoint)
    if (
        url.scheme != "http"
        or url.hostname not in {"127.0.0.1", "localhost", "::1"}
        or url.username
        or url.query
        or url.fragment
        or url.path != "/v1/chat/completions"
    ):
        raise ValueError("Expected a local llama.cpp chat endpoint")
    sha = digest(model_file)
    if sha != CONFIG["model_sha256"]:
        raise ValueError("Wrong model SHA-256")
    base = f"{url.scheme}://{url.netloc}"
    with urlopen(base + "/v1/models", timeout=CONFIG["timeout_seconds"]) as reply:
        ids = [entry["id"] for entry in json.load(reply)["data"]]
    if ids != ["qwen"]:
        raise ValueError(f"Expected the single alias qwen, got {ids}")
    with urlopen(base + "/props", timeout=CONFIG["timeout_seconds"]) as reply:
        props = json.load(reply)
    if Path(props.get("model_path", "")).resolve() != model_file.resolve():
        raise ValueError("Use the same absolute GGUF path for llama-server and --model-file")
    return {
        "endpoint": endpoint,
        "alias": ids[0],
        "gguf_sha256": sha,
        "file": model_file.name,
        "slots": props.get("total_slots"),
        "build_info": props.get("build_info"),
    }


def metadata(systems, server, dataset="historical"):
    cpu = platform.processor() or platform.machine()
    if Path("/proc/cpuinfo").exists():
        cpu = next(
            (
                line.split(":", 1)[1].strip()
                for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")
            ),
            cpu,
        )
    quota = Path("/sys/fs/cgroup/cpu.max")
    inputs = [*sources(), ROOT / DATASETS[dataset]]
    return {
        "schema_version": 3,
        "dataset_key": dataset,
        "barrier_timeout_s": BARRIER_TIMEOUT,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "systems": list(systems),
        "server": server,
        "config": dict(CONFIG, dataset=DATASETS[dataset]),
        "load_ids": [q["query_id"] for q in design(dataset)[1]],
        "platform": platform.platform(),
        "cpu": cpu,
        "visible_cpu_count": os.cpu_count(),
        "cpu_max": quota.read_text().strip() if quota.exists() else None,
        "python": platform.python_version(),
        "packages": {p: version(p) for p in ("numpy", "pandas", "scipy", "matplotlib")},
        "sha256": {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(inputs)},
    }


def collect(path, systems, server=None, dataset="historical"):
    if path.suffix != ".jsonl":
        raise ValueError("Choose a .jsonl output")
    path.parent.mkdir(parents=True, exist_ok=True)
    info = path.with_suffix(".metadata.json")
    if path.exists() or info.exists():
        raise FileExistsError("Use a new run name")
    meta = metadata(systems, server, dataset)
    partial = path.with_suffix(".partial")
    with partial.open("x", encoding="utf-8") as output:
        for level, blocks in groupby(schedule(tuple(systems), dataset), key=lambda block: block[0]):
            with ThreadPoolExecutor(max_workers=level) as pool:
                for _, rep, name, batch in blocks:
                    run_system(
                        pool,
                        systems[name],
                        batch,
                        name,
                        "evaluation" if rep else "warmup",
                        level,
                        rep,
                        output,
                    )
    meta["finished_utc"] = datetime.now(timezone.utc).isoformat()
    meta["log_sha256"] = digest(partial)
    with info.open("x", encoding="utf-8") as file:
        json.dump(meta, file, indent=2)
        file.write("\n")
    os.link(partial, path)  # Atomic publish without replacing another capture.
    partial.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8090/v1/chat/completions")
    parser.add_argument("--output", type=Path, default=ROOT / "runs/run.jsonl")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--model-file", type=Path)
    parser.add_argument("--dataset", choices=DATASETS, default="historical")
    parser.add_argument(
        "--preflight",
        action="store_true",
        help="Validate workload and probe the live server without collecting",
    )
    args = parser.parse_args()
    queries, matched, _ = design(args.dataset)
    systems = {"rules_v1": LegacyRules(), "rules_v2": MultilingualRules()}
    server = None
    if not args.offline:
        server = verify_server(args.endpoint, args.model_file)
        if server["slots"] != 4 or not str(server["build_info"]).startswith("b6500-"):
            raise ValueError("Expected llama.cpp b6500 with four slots")
        systems["llm"] = LlamaCppClassifier(
            args.endpoint,
            CONFIG["temperature"],
            CONFIG["seed"],
            CONFIG["max_tokens"],
            CONFIG["timeout_seconds"],
        )
        systems["llm"].classify("Is your office open today?")
    if args.preflight:
        print(
            json.dumps(
                dict(server=server, queries=len(queries), matched=len(matched), systems=list(systems)),
                indent=2,
            )
        )
        return
    collect(args.output, systems, server, args.dataset)
    print(args.output)


if __name__ == "__main__":
    main()
