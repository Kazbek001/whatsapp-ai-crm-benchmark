"""Compare two offline captures exactly, except timings, or compare shared rule rows."""

import argparse
import json
from pathlib import Path

from benchmark.analyze import load_evaluation


def rows(path, shared):
    load_evaluation(path, strict_source=True)
    result = []
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if shared and row["system"] == "llm":
            continue
        del row["latency_ms"]
        result.append(row)
    if shared:
        result.sort(
            key=lambda r: (r["system"], r["phase"], r["concurrency"], r["repetition"], r["query_id"])
        )
    return result


def compare(first, second, shared=False):
    a, b = rows(first, shared), rows(second, shared)
    if not a or len(a) != len(b):
        raise ValueError("Unmatched captures")
    for i, (left, right) in enumerate(zip(a, b, strict=True), 1):
        if left != right:
            raise ValueError(f"Non-timing fields differ at request {i}")
    print(f"Matched {len(a)} records excluding latency")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument(
        "--shared-rules", action="store_true", help="Ignore LLM rows and system block ordering"
    )
    args = parser.parse_args()
    compare(args.first, args.second, args.shared_rules)
