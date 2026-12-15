"""Check recorded sources independently from mandatory data and schedule validation."""

import warnings

from .workload import ROOT, digest


def sources(root=ROOT):
    return sorted(
        [
            *root.glob("assistant/**/*.py"),
            *root.glob("benchmark/**/*.py"),
            root / "config.json",
            root / "docs/prompt.txt",
        ]
    )


def verify_sources(recorded, dataset_path, strict=True, root=ROOT):
    # Enumerate only approved local paths. Never open paths supplied by a log.
    current = {p.relative_to(root).as_posix(): p for p in sources(root)}
    expected = set(recorded) - {dataset_path}
    problems = []
    for name in sorted(expected | current.keys()):
        if name not in current or not current[name].is_file():
            problems.append(f"missing or unsupported file {name}")
        elif name not in expected:
            problems.append(f"unrecorded file {name}")
        elif digest(current[name]) != recorded[name]:
            problems.append(f"modified file {name}")
    if problems:
        message = "Capture source mismatch: " + ", ".join(problems)
        if strict:
            raise ValueError(message)
        warnings.warn("Archived analysis only. " + message, RuntimeWarning, stacklevel=2)
    return problems
