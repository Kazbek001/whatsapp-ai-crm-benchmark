"""One fixed design for collection and validation. Never inspect predictions here."""

import csv
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from assistant.crm import extract_case_ref
from assistant.labels import INTENTS

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
HOLDOUT = "data/holdout/questions.csv"
DATASETS = {"historical": CONFIG["dataset"], "holdout": HOLDOUT}
LANGUAGES = ("en", "ru", "kk")
SYSTEMS = ("rules_v1", "rules_v2", "llm")
FIELDS = ["query_id", "question", "expected_intent", "expected_case_ref", "language"]


def digest(path):
    with Path(path).open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def read_queries(path):
    with Path(path).open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        if reader.fieldnames != FIELDS:
            raise ValueError("Unexpected CSV header")
        rows = list(reader)
    seen = set()
    for row in rows:
        if (
            set(row) != set(FIELDS)
            or None in row.values()
            or not row["query_id"].strip()
            or row["query_id"] in seen
            or not row["question"].strip()
            or row["language"] not in LANGUAGES
            or row["expected_intent"] not in INTENTS
            or row["expected_case_ref"] != extract_case_ref(row["question"])
        ):
            raise ValueError(f"Invalid or duplicate query {row.get('query_id')}")
        seen.add(row["query_id"])
    return rows


def load_queries_subset(queries, per_intent=CONFIG["load_queries_per_intent"]):
    """Rotate the extra language across intents. Sample sorted IDs without replacement."""
    rng = random.Random(CONFIG["seed"])
    result = []
    for i, intent in enumerate(INTENTS):
        for j, lang in enumerate(LANGUAGES):
            base, extra = divmod(per_intent, len(LANGUAGES))
            count = base + int((j - i) % len(LANGUAGES) < extra)
            cell = sorted(
                (q for q in queries if q["expected_intent"] == intent and q["language"] == lang),
                key=lambda q: q["query_id"],
            )
            result.extend(rng.sample(cell, count))
    rng.shuffle(result)
    return result


def frozen_datasets():
    lines = (ROOT / "data/holdout/datasets.sha256").read_text(encoding="utf-8").splitlines()
    return {name: sha for sha, name in (line.split(maxsplit=1) for line in lines)}


def design(dataset="historical"):
    name = DATASETS[dataset]
    if digest(ROOT / name) != frozen_datasets()[name]:
        raise ValueError(f"Dataset differs from the frozen file: {name}")
    queries = read_queries(ROOT / name)
    sizes = (4, 4, 4) if dataset == "holdout" else (10, 5, 3)
    counts = Counter((q["expected_intent"], q["language"]) for q in queries)
    if counts != {(i, lang): n for i in INTENTS for lang, n in zip(LANGUAGES, sizes, strict=True)}:
        raise ValueError("Unexpected evaluation strata")
    subset = load_queries_subset(queries)
    warmup = [
        {
            "query_id": f"W{i}",
            "language": "en",
            "expected_case_ref": "",
            "question": f"Please tell me your opening hours on day {i}.",
            "expected_intent": "business_hours",
        }
        for i in range(1, CONFIG["warmup_requests_per_level"] + 1)
    ]
    return queries, subset, warmup


def schedule(systems, dataset="historical"):
    queries, subset, warmup = design(dataset)
    for level in CONFIG["concurrency_levels"]:
        for name in systems:
            yield level, 0, name, warmup
        for rep in range(1, CONFIG["repetitions"] + 1):
            # Same shuffled subset order at each level, embedded in the primary pass.
            rng = random.Random(CONFIG["seed"] + rep)
            batch = rng.sample(subset, len(subset))
            if level == 1:
                others = [q for q in queries if q not in subset]
                rng.shuffle(others)
                positions = set(rng.sample(range(len(queries)), len(subset)))
                matched = iter(batch)
                batch = [next(matched) if i in positions else others.pop() for i in range(len(queries))]
            offset = (rep - 1) % len(systems)
            for name in systems[offset:] + systems[:offset]:
                yield level, rep, name, batch
