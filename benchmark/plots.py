"""Generate vector and 300 dpi figures directly from a validated capture."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from assistant.labels import INTENTS

from .analyze import cli_args, load_evaluation, summarize
from .workload import SYSTEMS

LABEL = {"rules_v1": "Python legacy", "rules_v2": "Python multilingual v2", "llm": "Local Qwen"}
COLOR = dict(zip(SYSTEMS, ["#506178", "#00786f", "#b34a14"]))
MARKER = dict(zip(SYSTEMS, ["o", "s", "^"]))
plt.rcParams.update(
    {
        "font.size": 11,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#a2adb9",
        "text.color": "#172f43",
        "pdf.fonttype": 42,
    }
)


def save(fig, path, title, note):
    fig.suptitle(title, fontsize=16, weight="bold", y=0.96)
    fig.text(0.5, 0.035, note, ha="center", fontsize=10)
    fig.tight_layout(rect=(0.02, 0.085, 0.98, 0.83))
    fig.savefig(path.with_suffix(".pdf"), metadata={"CreationDate": None})
    fig.savefig(path.with_suffix(".png"), dpi=300)
    plt.close(fig)


def intervals(ax, x, values, low, high, system):
    color = COLOR[system]
    ax.vlines(x, low, high, color=color, linewidth=2)
    for bounds in (low, high):
        ax.plot(x, bounds, "_", color=color, ms=12)
    ax.plot(x, values, marker=MARKER[system], color=color, label=LABEL[system], lw=1.6, ms=7)


def figures(log, out=None, *, strict_source=True):
    _, evaluation = load_evaluation(log, strict_source=strict_source)
    out = out or log.with_suffix("") / "figures"
    out.mkdir(parents=True, exist_ok=True)
    summary = summarize(evaluation)
    primary = summary[summary.scope.eq("primary")].set_index("system")
    systems = [s for s in SYSTEMS if s in primary.index]
    note = f"{primary.queries.iloc[0]} queries × 3 repetitions per system at concurrency 1"
    fig, (acc, err) = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
    for i, s in enumerate(systems):
        row = primary.loc[s]
        intervals(acc, [i], [row.accuracy_pct], [row.accuracy_ci_low_pct], [row.accuracy_ci_high_pct], s)
        err.bar(i, row.error_rate_pct, color=COLOR[s], width=0.48)
        for ax, val, y in [
            (acc, row.accuracy_pct, row.accuracy_ci_high_pct),
            (err, row.error_rate_pct, row.error_rate_pct),
        ]:
            ax.text(i, y + 3, f"{val:.2f}%", ha="center", fontsize=10)
    for ax, title in zip((acc, err), ("Intent accuracy (%)", "Request errors (%)")):
        ax.set(xlim=(-0.5, len(systems) - 0.5), ylim=(0, 115), yticks=range(0, 101, 20), ylabel=title)
        ax.set_xticks(
            range(len(systems)),
            [
                LABEL[s].replace("Python ", "Python\n").replace("multilingual v2", "multilingual\nv2")
                for s in systems
            ],
        )
        ax.grid(axis="y", alpha=0.22)
    save(
        fig,
        out / "overall",
        "Classification and reliability",
        note + "   •   95% query bootstrap intervals for accuracy",
    )

    one = evaluation[evaluation.concurrency.eq(1)]
    rates = (
        one.groupby(["expected_intent", "system"]).correct.mean().unstack().loc[list(INTENTS), systems]
    )
    fig, ax = plt.subplots(figsize=(10, 5))
    rates.index = [s.replace("_", " ").capitalize() for s in INTENTS]
    (rates * 100).rename(columns=LABEL).plot.bar(
        ax=ax, color=[COLOR[s] for s in systems], width=0.76, rot=0
    )
    ax.set(ylim=(0, 122), yticks=range(0, 101, 20), xlabel="", ylabel="Accuracy (%)")
    ax.legend(ncol=len(systems), loc="upper center", frameon=False)
    ax.grid(axis="y", alpha=0.22)
    save(
        fig,
        out / "accuracy_by_intent",
        "Which messages were routed correctly?",
        f"{one.query_id.nunique() // len(INTENTS)} queries × 3 repetitions per intent and system at concurrency 1   •   Failures count as incorrect",
    )

    load = summary[summary.scope.eq("matched_load")]
    fig, axes = plt.subplots(1, 3, figsize=(12, 5))
    for s in systems:
        d = load[load.system.eq(s)].sort_values("concurrency")
        intervals(axes[0], d.concurrency, d.median_ms, d.median_ci_low_ms, d.median_ci_high_ms, s)
        for ax, field in zip(axes[1:], ("p95_ms", "p99_ms")):
            ax.plot(d.concurrency, d[field], marker=MARKER[s], color=COLOR[s], label=LABEL[s])
    for ax, title in zip(axes, ("Median with 95% CI", "P95", "P99")):
        ax.set(title=title, xlabel="Concurrent requests", xticks=[1, 2, 4], xlim=(0.7, 4.3))
        if load.successes.any():
            ax.set_yscale("log")
        ax.grid(alpha=0.25)
    axes[0].set_ylabel("Request time (ms, log scale)")
    fig.legend(
        *axes[0].get_legend_handles_labels(),
        loc="upper center",
        bbox_to_anchor=(0.5, 0.91),
        frameon=False,
        ncol=len(systems),
    )
    save(
        fig,
        out / "latency_vs_load",
        "Matched multilingual workload",
        "24 queries × 3 repetitions per load and system   •   Successful calls only   •   Query bootstrap for medians",
    )

    fig, ax = plt.subplots(figsize=(9, 5))
    for i, s in enumerate(systems):
        values = one.loc[one.system.eq(s) & one.success, "latency_ms"]
        if len(values):
            ax.boxplot(
                values,
                positions=[i],
                widths=0.35,
                patch_artist=True,
                boxprops={"facecolor": COLOR[s]},
                medianprops={"color": "white"},
                manage_ticks=False,
            )
    ax.set_xticks(
        range(len(systems)), [f"{LABEL[s]}\n{primary.loc[s, 'successes']} successes" for s in systems]
    )
    if one.success.any():
        ax.set_yscale("log")
    ax.set_ylabel("Request time (ms, log scale)")
    save(
        fig,
        out / "latency_boxplot",
        "Successful requests at concurrency 1",
        note + "   •   Boxes span P25–P75, whiskers extend up to 1.5 IQR",
    )


if __name__ == "__main__":
    args = cli_args()
    figures(args.log, args.out / "figures", strict_source=args.strict)
