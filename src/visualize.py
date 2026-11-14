"""Export print-friendly latency figures in vector PDF and 300 DPI PNG."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns

STYLE = {
    "rule_based": ("Java rule-based", "o", "-"),
    "llm": ("Local Qwen LLM", "s", "--"),
}
COLORS = dict(zip(STYLE, sns.color_palette("colorblind", 2)))


def save(fig, path):
    for suffix in (".pdf", ".png"):
        fig.savefig(Path(path).with_suffix(suffix), dpi=300, bbox_inches="tight")


def create_figures(evaluation, summary, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", context="notebook")
    paths = [output_dir / "fig1_latency_vs_load", output_dir / "fig2_distribution_boxplot"]

    fig, ax = plt.subplots(figsize=(8.4, 5.2), layout="constrained")
    for system, (label, marker, linestyle) in STYLE.items():
        rows = summary.loc[
            summary["scope"].eq("matched_load") & summary["system"].eq(system)
        ].sort_values("concurrency")
        point = rows["median_ms"].to_numpy()
        bounds = rows[["median_ci_low_ms", "median_ci_high_ms"]].to_numpy().T
        errors = np.maximum(0, np.array([point - bounds[0], bounds[1] - point]))
        ax.errorbar(rows["concurrency"], point, yerr=errors, color=COLORS[system],
                    label=label, marker=marker, linestyle=linestyle,
                    markersize=8, linewidth=2.0, elinewidth=2.8,
                    capsize=9, capthick=2.4, zorder=4)
        for x, med, low, high in zip(rows["concurrency"], point, bounds[0], bounds[1]):
            offset = (12, -20) if system == "llm" else (12, 10)
            ax.annotate(f"{med:.2f} ms\n95% CI [{low:.2f}, {high:.2f}]",
                        xy=(x, med), xytext=offset, textcoords="offset points",
                        fontsize=8, color=COLORS[system], va="bottom" if system == "rule_based" else "top",
                        bbox=dict(facecolor="white", edgecolor="none", alpha=0.75, pad=1.5))
    ax.set(yscale="log", xlabel="Concurrent requests (count)", ylabel="Median latency (ms)",
           title="Response latency by concurrent load", xticks=[1, 2], xlim=(0.7, 2.63))
    ax.legend(title="Median and bootstrap 95% CI", loc="center right")
    fig.text(0.02, -0.02, "Same 24 queries at both loads. Successful responses only; CI values annotated.", fontsize=9)
    save(fig, paths[0])
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.4, 5.2), layout="constrained")
    primary = evaluation.loc[evaluation["concurrency"].eq(1) & evaluation["success"]]
    for index, (system, (label, marker, linestyle)) in enumerate(STYLE.items(), 1):
        values = primary.loc[primary["system"].eq(system), "latency_ms"]
        row = summary.loc[summary["scope"].eq("primary") & summary["system"].eq(system)].iloc[0]
        ax.boxplot(values, positions=[index], widths=0.34, manage_ticks=False,
                   boxprops={"color": COLORS[system], "linestyle": linestyle, "linewidth": 1.8},
                   whiskerprops={"color": COLORS[system], "linewidth": 1.3},
                   capprops={"color": COLORS[system], "linewidth": 1.3},
                   medianprops={"color": "black", "linewidth": 2.0},
                   flierprops={"marker": marker, "markersize": 3,
                               "markeredgecolor": COLORS[system], "alpha": 0.6})
        point = row["median_ms"]
        ax.errorbar(index + 0.28, point,
                    yerr=[[max(0, point - row["median_ci_low_ms"])],
                          [max(0, row["median_ci_high_ms"] - point)]],
                    color=COLORS[system], marker=marker, markersize=8,
                    elinewidth=2.8, capsize=9, capthick=2.5, linestyle="none", zorder=5)
        ax.annotate(f"Median {point:.3f} ms\n95% CI [{row['median_ci_low_ms']:.3f}, {row['median_ci_high_ms']:.3f}]",
                    xy=(index + 0.28, point), xytext=(8, 9 if index == 1 else -14),
                    textcoords="offset points", fontsize=8, color=COLORS[system],
                    va="bottom" if index == 1 else "top",
                    bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=1.5))
    ax.set(yscale="log", ylabel="Response latency (ms)", xlabel="Assistant",
           title="Distribution of response times at concurrency 1")
    ax.set_xticks([1, 2], [style[0] for style in STYLE.values()])
    ax.set_xlim(0.55, 2.85)
    fig.text(0.02, -0.02,
             "Boxes: Q1-Q3; whiskers: 1.5 x IQR. Side markers: median bootstrap 95% CI (also labeled).",
             fontsize=9)
    save(fig, paths[1])
    plt.close(fig)
    return [path.with_suffix(".png") for path in paths]


if __name__ == "__main__":
    from process_data import ROOT, load_evaluation, summarize

    _, data = load_evaluation(ROOT / "data/raw/test_run.jsonl")
    create_figures(data, summarize(data), ROOT / "reports/figures")
