"""Figure: frozen v1 held-out results (20 tasks x 2 repeats). Paired difference from the unmodified agent (A) in
resolve rate and in policy cost, per configuration: task-level means with 95% paired task-bootstrap intervals (tasks
are the units; repeats averaged first). Absolute levels are listed in the CSV.

Source: results/raw/heldout/ledger.jsonl and results/eval/heldout/verdicts.jsonl, via gate.analyze.
Run: uv run --group figures python figures/fig_v1_results.py  -> figures/fig_v1_results.{svg,png,csv}
"""

import csv

import numpy as np
from style import SCALE, ACCENT, DARK, INK, MID, OUT, plt, save

from gate.analyze import contrast, load, run_table, task_means

CONFIGS = ["R", "B-jev", "B-oai", "C-jev", "C-oai", "D-jev", "D-oai"]
LABELS = {"R": "R  reject once (published)", "B-jev": "B-jev  judge, no check", "B-oai": "B-oai  judge, no check",
          "C-jev": "C-jev  rule-chosen check", "C-oai": "C-oai  rule-chosen check",
          "D-jev": "D-jev  model-chosen check", "D-oai": "D-oai  model-chosen check"}


def main():
    records, verdicts = load(["heldout"])
    rows = run_table(records, verdicts)
    resolved, cost = task_means(rows, "resolved"), task_means(rows, "policy_cost")
    table = []
    for c in ["A"] + CONFIGS:
        rd, cd = contrast(resolved, c, "A"), contrast(cost, c, "A")
        table.append({"config": c, "tasks": rd["tasks"], "resolve_rate": np.mean(list(resolved[c].values())),
                      "d_resolve": rd["mean_diff"], "d_resolve_lo": rd["ci_low"], "d_resolve_hi": rd["ci_high"],
                      "cost_usd": np.mean(list(cost[c].values())), "d_cost": cd["mean_diff"],
                      "d_cost_lo": cd["ci_low"], "d_cost_hi": cd["ci_high"]})
    assert abs(table[0]["resolve_rate"] - 0.65) < 1e-9 and abs(table[1]["resolve_rate"] - 0.725) < 1e-9, \
        "numbers differ from RESULTS.md"
    with (OUT / "fig_v1_results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    rows_ = table[1:][::-1]
    y = np.arange(len(rows_))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True, gridspec_kw={"wspace": 0.08})
    for ax, key, xlabel in ((a1, "d_resolve", "Resolve rate minus A (fraction of tasks)"),
                            (a2, "d_cost", "Policy cost minus A (US$ per run)")):
        v = np.array([r[key] for r in rows_])
        lo, hi = np.array([r[key + "_lo"] for r in rows_]), np.array([r[key + "_hi"] for r in rows_])
        ax.hlines(y, lo, hi, color=INK, lw=1.4)
        for yi, (r, vi) in enumerate(zip(rows_, v)):
            ax.plot(vi, yi, marker="s" if r["config"] == "R" else "o", ms=9 * SCALE,
                    color=ACCENT if r["config"] == "R" else (DARK if r["config"][0] == "D" else MID), mec=INK)
        ax.axvline(0, color=INK, lw=0.9, ls="--")
        ax.set_xlabel(xlabel)
    a1.set_yticks(y, [LABELS[r["config"]] for r in rows_])
    a1.set_xlim(-0.2, 0.25)
    a1.set_title("Correctness (A resolves 0.65)")
    a2.set_title(f"Cost (A costs ${table[0]['cost_usd']:.3f} per run)")
    fig.suptitle("Frozen v1 held-out run: 20 SWE-bench Verified tasks x 2 repeats (GPT-5.4 mini, mini-SWE-agent 2.4.6).\n"
                 "Points: paired task-level difference from the unmodified agent A; lines: 95% paired task-bootstrap "
                 "intervals.", fontsize=11 * SCALE, y=1.04)
    save(fig, "fig_v1_results")


if __name__ == "__main__":
    main()
