"""Compare the uploaded and revised rule sets on the same query IDs within each set."""

import csv

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from benchmark.workload import ROOT, read_queries

REPORT = ROOT / "reports/v2"


def outcomes(file, truth):
    with (REPORT / file).open(encoding="utf-8", newline="") as stream:
        rows = [r for r in csv.DictReader(stream) if r["system"] == "MultilingualRules"]
    by_id = {r["query_id"]: r for r in rows}
    if len(rows) != len(by_id) or set(by_id) != set(truth):
        raise ValueError("Unmatched questions")
    if any(by_id[k]["expected_intent"] != v for k, v in truth.items()):
        raise ValueError("Unmatched labels")
    return np.array([int(by_id[k]["predicted_intent"] == v) for k, v in truth.items()])


def compare():
    fig, ax = plt.subplots(figsize=(8.5, 4.3))
    for y, (name, dataset, before) in enumerate(
        [
            ("New challenge", "challenge", "before_challenge"),
            ("Reused evaluation", "evaluation_questions", "before"),
        ]
    ):
        truth = {
            q["query_id"]: q["expected_intent"] for q in read_queries(ROOT / f"data/eval/{dataset}.csv")
        }
        old = outcomes(before + ".csv", truth)
        new = outcomes(dataset + ".csv", truth)
        diff = new - old
        draws = np.random.default_rng(42).choice(diff, (2000, len(diff)))
        print(
            name,
            "gains",
            sum(diff == 1),
            "losses",
            sum(diff == -1),
            "delta (pp)",
            100 * diff.mean(),
            "exploratory 95% interval",
            np.percentile(draws.mean(axis=1) * 100, [2.5, 97.5]),
        )
        for offset, values, version, color in [
            (-0.16, old, "Uploaded", "#51617b"),
            (0.16, new, "Revised", "#00786f"),
        ]:
            value = 100 * values.mean()
            ax.barh(y + offset, value, height=0.26, color=color, label=version if y == 0 else None)
            ax.text(
                value - 1.8,
                y + offset,
                f"{values.sum()}/{len(values)}   {value:.1f}%",
                color="white",
                ha="right",
                va="center",
                weight="bold",
            )
    ax.set_yticks([0, 1], ["New challenge", "Reused evaluation"])
    ax.set(xlim=(0, 100), xlabel="Correct intent (%)")
    ax.spines[["top", "left", "right"]].set_visible(False)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.set_axisbelow(True)
    ax.grid(axis="x", alpha=0.2)
    fig.suptitle(
        "Multilingual rules improved mainly on familiar messages", weight="bold", fontsize=15, y=0.96
    )
    fig.legend(loc="upper center", bbox_to_anchor=(0.56, 0.9), ncol=2, frameon=False)
    fig.text(
        0.5,
        0.045,
        "One prediction per synthetic message. Both sets were visible to the project reviewer.",
        ha="center",
    )
    fig.tight_layout(rect=(0.015, 0.085, 1, 0.82))
    fig.savefig(REPORT / "comparison.png", dpi=300)
    fig.savefig(REPORT / "comparison.pdf", metadata={"CreationDate": None})


if __name__ == "__main__":
    compare()
