"""Figure: v2 results on the fresh eval2 set (20 tasks x 2 repeats). Paired difference in resolve rate from the
unmodified agent (A) and from reject-once (R), and policy cost per run, per configuration. Task-level means with 95%
paired task-bootstrap intervals (tasks are the units; repeats averaged first).

Source: results/raw/eval2 + results/eval/eval2 via gate.analyze2.
Run: uv run --group figures python figures/fig_v2_results.py [phase] [task_set] -> figures/fig_v2_results.{svg,png,csv}
"""

import csv
import json
import sys

import numpy as np
from style import SCALE, ACCENT, DARK, INK, MID, OUT, ROOT, plt, save

from gate.analyze import contrast, task_means
from gate.analyze2 import load, run_rows

ORDER = ["R", "R2", "K", "K0", "RK", "E2", "FR"]
LABELS = {"R": "R  reject once (published)", "R2": "R2  reject twice", "K": "K  published critic + feedback",
          "K0": "K0  critic objection, generic message", "RK": "RK  reject once, critic feedback if objects",
          "E2": "E2  verified failures only, no judge", "FR": "FR  fresh restart, previous patch as fact"}


def main(phase="eval2", task_set="eval2"):
    records, verdicts = load([phase])
    difficulty = {t["instance_id"]: t["difficulty"] for t in json.loads((ROOT / "tasks" / f"{task_set}.json").read_text())}
    rows = run_rows(records, verdicts, difficulty)
    resolved, cost = task_means(rows, "resolved"), task_means(rows, "policy_cost")
    configs = [c for c in ORDER if c in resolved]
    table = []
    for c in ["A"] + configs:
        ra, rr, ca = contrast(resolved, c, "A"), contrast(resolved, c, "R"), contrast(cost, c, "A")
        table.append({"config": c, "tasks": ra["tasks"], "resolve_rate": np.mean(list(resolved[c].values())),
                      "d_vs_A": ra["mean_diff"], "d_vs_A_lo": ra["ci_low"], "d_vs_A_hi": ra["ci_high"],
                      "d_vs_R": rr["mean_diff"], "d_vs_R_lo": rr["ci_low"], "d_vs_R_hi": rr["ci_high"],
                      "cost_usd": np.mean(list(cost[c].values())), "d_cost": ca["mean_diff"],
                      "d_cost_lo": ca["ci_low"], "d_cost_hi": ca["ci_high"]})
    with (OUT / "fig_v2_results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    rows_ = [t for t in table if t["config"] != "A"][::-1]
    y = np.arange(len(rows_))
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), sharey=True, gridspec_kw={"wspace": 0.08})
    for ax, key, xlabel, title in (
            (axes[0], "d_vs_A", "Resolve rate minus A", f"vs unmodified A ({table[0]['resolve_rate']:.2f})"),
            (axes[1], "d_vs_R", "Resolve rate minus R", "vs published reject-once R"),
            (axes[2], "d_cost", "Policy cost minus A (US$ per run)", f"Cost (A ${table[0]['cost_usd']:.3f} per run)")):
        for yi, r in enumerate(rows_):
            if key == "d_vs_R" and r["config"] == "R":
                continue
            ax.hlines(yi, r[key + "_lo"], r[key + "_hi"], color=INK, lw=1.4)
            ax.plot(r[key], yi, marker="s" if r["config"] in ("R", "R2") else "o", ms=9 * SCALE, mec=INK,
                    color=ACCENT if r["config"] in ("R", "R2") else (DARK if r["config"] in ("K", "RK") else MID))
        ax.axvline(0, color=INK, lw=0.9, ls="--")
        ax.set_xlabel(xlabel)
        ax.set_title(title, fontsize=12 * SCALE)
    axes[0].set_yticks(y, [LABELS[r["config"]] for r in rows_])
    for ax in axes[:2]:
        ax.set_xlim(-0.3, 0.3)
    fig.suptitle(f"v2 on a fresh evaluation set ({phase}: 20 SWE-bench Verified tasks x 2 repeats, frozen before running).\n"
                 "Points: paired task-level differences; lines: 95% paired task-bootstrap intervals.", fontsize=11 * SCALE, y=1.05)
    save(fig, "fig_v2_results")


if __name__ == "__main__":
    main(*sys.argv[1:])
