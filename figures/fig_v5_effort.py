"""Figure: v5, decisions during coding. Solve rate, mean API cost and mean end-to-end runtime per run for fixed low,
medium and high thinking and the three low/high switches (rule, Jev, OpenAI Decisions) on the 80 held-out tasks, with
the 55-task dev screen's solve rate beside it and the paired difference from fixed medium (95% task bootstrap).

Sources: results/raw/v5-{fresh,dev}/ledger.jsonl + results/eval/v5-{fresh,dev}/verdicts.jsonl via analysis/v5_effort.py.
Run: uv run --group figures python figures/fig_v5_effort.py -> figures/fig_v5_effort.{svg,png,csv}
"""

import csv
import statistics as st
import sys

from style import INK, MID, OUT, PALE, ROOT, plt, save

sys.path.insert(0, str(ROOT / "analysis"))
import v5_effort  # noqa: E402

ARMS = [("L", "Fixed low", "fixed"), ("M", "Fixed medium", "fixed"), ("H", "Fixed high", "fixed"),
        ("RS", "Rule switch", "switch"), ("JS", "Jev switch", "switch"), ("OS", "OpenAI Decisions switch", "switch")]


def per_arm(rows, arm, field):
    vals = [r[field] for r in rows if r["arm"] == arm and r[field] is not None]
    return sum(vals) / len(vals)


def main():
    fresh, dev = v5_effort.load(["v5-fresh"]), v5_effort.load(["v5-dev"])
    table = []
    for arm, label, group in ARMS:
        vs_m = v5_effort.compare(fresh, arm, "M") if arm != "M" else None
        table.append({
            "arm": arm, "label": label, "group": group,
            "tasks_heldout": len({r["task"] for r in fresh if r["arm"] == arm}),
            "solve_heldout": per_arm(fresh, arm, "solved"), "solve_dev": per_arm(dev, arm, "solved"),
            "cost_heldout": per_arm(fresh, arm, "cost"), "wall_heldout": per_arm(fresh, arm, "wall"),
            "wall_median_heldout": st.median(r["wall"] for r in fresh if r["arm"] == arm),
            "high_share_heldout": per_arm(fresh, arm, "high"),
            "d_vs_M": vs_m["diff"] if vs_m else 0.0, "d_vs_M_lo": vs_m["lo"] if vs_m else 0.0,
            "d_vs_M_hi": vs_m["hi"] if vs_m else 0.0,
            "cost_ratio_vs_M": vs_m["cost_ratio"][0] if vs_m else 1.0,
            "wall_ratio_vs_M": vs_m["wall_ratio"][0] if vs_m else 1.0})
    with (OUT / "fig_v5_effort.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows({k: (f"{v:.6f}" if isinstance(v, float) else v) for k, v in r.items()} for r in table)

    rows_ = table[::-1]
    ys = range(len(rows_))
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.8), sharey=True, gridspec_kw={"width_ratios": [1.3, 1, 1]})
    ax = axes[0]
    for y, r in zip(ys, rows_):
        ax.plot(r["solve_dev"], y, "o", ms=11, mfc="white", mec=MID, mew=1.6)
        ax.plot(r["solve_heldout"], y, "o", ms=8, color=INK if r["arm"] == "M" else MID, mec=INK)
    ax.set_xlim(0.55, 0.80)
    ax.set_title("Solve rate (filled: 80 held-out tasks; ring: 55-task dev screen)", fontsize=10, loc="left")
    ax.set_yticks(list(ys), [r["label"] for r in rows_])
    for ax, field, title, fmt in ((axes[1], "cost_heldout", "Mean API cost per run ($)", "${:.3f}"),
                                  (axes[2], "wall_heldout", "Mean runtime per run (s)", "{:.0f} s")):
        for y, r in zip(ys, rows_):
            ax.barh(y, r[field], color=INK if r["arm"] == "M" else PALE, edgecolor=INK, height=0.6)
            ax.text(r[field], y, " " + fmt.format(r[field]), va="center", fontsize=9)
        ax.set_title(title, fontsize=10, loc="left")
        ax.set_xlim(0, max(r[field] for r in rows_) * 1.35)
    for ax in axes:
        ax.axhline(2.5, color=INK, lw=0.6)
    save(fig, "fig_v5_effort")
    print("wrote figures/fig_v5_effort.{svg,png,csv}")


if __name__ == "__main__":
    main()
