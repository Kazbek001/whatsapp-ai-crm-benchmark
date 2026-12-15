"""Validate the locked research inputs without running a classifier."""

import csv
import re
import unicodedata
from collections import Counter

from assistant.labels import INTENTS
from benchmark.workload import LANGUAGES, ROOT, digest, frozen_datasets, read_queries


def normalized(text):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))


def csv_rows(relative):
    with (ROOT / relative).open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        if len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError(f"Duplicate columns in {relative}")
        rows = list(reader)
        if (not rows and (ROOT / relative).name != "errors.csv") or any(
            None in row or None in row.values() for row in rows
        ):
            raise ValueError(f"Invalid CSV width in {relative}")
        return rows


def check_data():
    locked = frozen_datasets()
    if set(locked) != {
        str(p.relative_to(ROOT).as_posix())
        for sub in ("dev", "eval", "holdout")
        for p in (ROOT / "data" / sub).glob("*.csv")
    }:
        raise ValueError("Dataset inventory changed")
    for line in (ROOT / "data/holdout/classifiers.sha256").read_text().splitlines():
        sha, path = line.split(maxsplit=1)
        if digest(ROOT / path) != sha:
            raise ValueError(f"Frozen classification input changed: {path}")
    seen = {}
    ids = set()
    for name, sha in locked.items():
        if digest(ROOT / name) != sha:
            raise ValueError(f"Frozen dataset changed: {name}")
        if name.endswith("legacy_10_questions.csv"):
            rows = [dict(r, language="en", query_id=r["id"]) for r in csv_rows(name)]
        else:
            rows = read_queries(ROOT / name)
        for r in rows:
            key = normalized(r["question"]) or r["question"].strip()
            if key in seen or r["query_id"] in ids:
                raise ValueError(f"Duplicate query or ID: {r['query_id']} / {seen.get(key)}")
            ids.add(r["query_id"])
            seen[key] = r["query_id"]
            if r["expected_intent"] not in INTENTS or r["language"] not in LANGUAGES:
                raise ValueError(r["query_id"])
        languages = Counter(r["language"] for r in rows)
        intents = Counter(r["expected_intent"] for r in rows)
        print(name, len(rows), dict(languages), dict(intents))
        if name.startswith(("data/eval/", "data/holdout/")):
            counts = Counter((r["expected_intent"], r["language"]) for r in rows)
            sizes = {108: (10, 5, 3), 36: (2, 2, 2), 72: (4, 4, 4)}[len(rows)]
            if counts != {
                (i, lang): s for i in INTENTS for lang, s in zip(LANGUAGES, sizes, strict=True)
            }:
                raise ValueError(f"Unexpected strata in {name}")
    if csv_rows("data/sample/questions.csv") != csv_rows("data/dev/legacy_10_questions.csv"):
        raise ValueError("Legacy sample diverged")
    if csv_rows("data/sample/evaluation_questions.csv") != [
        {k: v for k, v in r.items() if k != "language"}
        for r in csv_rows("data/eval/evaluation_questions.csv")
    ]:
        raise ValueError("Original labels or messages changed")
    paths = [p for p in ROOT.rglob("*.csv") if p.relative_to(ROOT).parts[0] in ("data", "reports")]
    for p in paths:
        csv_rows(p)
    print(
        len(ids),
        "unique canonical IDs and texts.",
        len(paths),
        "CSV files parsed. Two historical mirrors confirmed.",
    )
    return len(ids)


if __name__ == "__main__":
    check_data()
