"""Figure: the one consistent effect. Reject-once (R) minus the unmodified agent (A) on three disjoint task sets, and
pooled over the two held-out sets (post hoc), next to the best judged/critic policy of each set. Paired task-level
means with 95% task-bootstrap intervals.

Sources: results/raw/{heldout,dev2,eval2} + results/eval/{...} via gate.analyze / gate.analyze2.
Run: uv run --group figures python figures/fig_r_replication.py -> figures/fig_r_replication.{svg,png,csv}
"""

import csv

import numpy as np
from style import SCALE, ACCENT, INK, MID, OUT, plt, save

from gate.analyze import bootstrap_ci, contrast, load, run_table, sign_flip_p, task_means
from gate.analyze2 import load as load2
from gate.analyze2 import run_rows


def diffs(rows, a, b):
    return contrast(task_means(rows, "resolved"), a, b)["diffs"]


def main():
    v1 = run_table(*load(["heldout"]))
    d2 = run_rows(*load2(["dev2"]), {})
    e2 = run_rows(*load2(["eval2"]), {})
    entries = [("v1 held-out (20 tasks)", diffs(v1, "R", "A"), "R"),
               ("v2 dev2, screening (10 tasks)", diffs(d2, "R", "A"), "R"),
               ("v2 eval2, fresh (20 tasks)", diffs(e2, "R", "A"), "R")]
    pooled = list(entries[0][1].values()) + list(entries[2][1].values())
    entries.append(("held-out pooled, post hoc (40 tasks)", dict(enumerate(pooled)), "R"))
    others = [("v1 best judge: B-jev", diffs(v1, "B-jev", "A")), ("v2 critic K (eval2)", diffs(e2, "K", "A")),
              ("v2 RK (eval2)", diffs(e2, "RK", "A")), ("v2 fresh restart FR (eval2)", diffs(e2, "FR", "A"))]
    table = []
    for name, d, *_ in entries + [(n, d) for n, d in others]:
        v = list(d.values())
        lo, hi = bootstrap_ci(v)
        table.append({"comparison": name, "tasks": len(v), "mean_diff": float(np.mean(v)), "ci_low": lo, "ci_high": hi,
                      "p_signflip": sign_flip_p(v), "tasks_better": sum(x > 0 for x in v), "tasks_worse": sum(x < 0 for x in v)})
    with (OUT / "fig_r_replication.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    rows_ = table[::-1]
    poster = SCALE > 1                  # poster: narrower and taller so labels print larger; the panel heading names it
    fig, ax = plt.subplots(figsize=(8.0, 6.0) if poster else (10.5, 4.8))
    for i, r in enumerate(rows_):
        is_r = i >= len(others)
        ax.hlines(i, r["ci_low"], r["ci_high"], color=INK, lw=1.4)
        ax.plot(r["mean_diff"], i, marker="s" if is_r else "o", ms=9 * SCALE, color=ACCENT if is_r else MID, mec=INK)
        ax.text(0.33, i, f"{r['tasks_better']} up / {r['tasks_worse']} down, p={r['p_signflip']:.2f}", va="center",
                fontsize=(10.5 if poster else 9) * SCALE)
    ax.axvline(0, color=INK, lw=0.9, ls="--")
    ax.axhline(len(others) - 0.5, color=INK, lw=0.6)
    ax.set_yticks(range(len(rows_)), [("R vs A: " + r["comparison"]) if i >= len(others) else r["comparison"] + " vs A"
                                     for i, r in enumerate(rows_)])
    ax.set_xlim(-0.25, 0.55)
    ax.set_xlabel("Resolve rate minus unmodified agent (task-level, 95% CI)" if poster else
                  "Resolve rate difference from the unmodified agent (task-level, 95% bootstrap)")
    if not poster:
        ax.set_title("A blind second chance (R) is the one gain that replicates; informed policies do not beat it",
                     fontsize=11 * SCALE)
    save(fig, "fig_r_replication")


if __name__ == "__main__":
    main()
