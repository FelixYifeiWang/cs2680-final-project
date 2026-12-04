"""Complementarity of independent attempts (read-only; verdicts only, no new generation).

    uv run python analysis/independent_attempts.py   # writes results/analysis/independent-attempts/COMPLEMENTARITY.md

Each task's two repeats start from the same issue in fresh containers, so their first submissions are independent
attempts. Best-of-2 oracle = a task counts as solved if either attempt is. It is compared with one attempt (the mean
of the two) and with the single-agent continuation baseline at about the same budget: reject-once R, whose cost is one
attempt plus one continuation. The go/no-go decision uses development sets only; held-out sets are listed for
description and did not inform it.
"""

import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gate.common import Ledger  # noqa: E402

OUT = ROOT / "results/analysis/independent-attempts"
SETS = (("dev", "development (decision)"), ("dev2", "development (decision)"),
        ("heldout", "held-out v1 (description only)"), ("eval2", "eval2 (description only)"))


def summarize(phase):
    recs = Ledger(ROOT / f"results/raw/{phase}/ledger.jsonl").read()
    ver = {(v["instance_id"], v["patch_sha"]): v["resolved"]
           for v in Ledger(ROOT / f"results/eval/{phase}/verdicts.jsonl").read() if v["status"] in ("graded", "empty")}
    first, cost, r_ok, r_cost = {}, {}, {}, {}
    for r in recs:
        if r["kind"] == "prefix":
            key = (r["task"], r["repeat"])
            first[key] = bool(ver.get((r["task"], r["submission_sha"])))
            cost[key] = r.get("api_cost", 0.0)
    for r in recs:
        if r["kind"] == "branch" and r["config"] == "R":
            key = (r["task"], r["repeat"])
            r_ok[key] = bool(ver.get((r["task"], r.get("final_sha"))))
            r_cost[key] = cost[key] + r.get("api_cost", 0.0)
    tasks = sorted({t for t, _ in first})
    rows = []
    for t in tasks:
        a, b = first[(t, 1)], first[(t, 2)]
        rows.append({"phase": phase, "task": t, "attempt1": a, "attempt2": b, "discordant": a != b,
                     "R_rep1": r_ok.get((t, 1)), "R_rep2": r_ok.get((t, 2))})
    summary = {
        "phase": phase, "tasks": len(tasks),
        "single_attempt": float(np.mean([(r["attempt1"] + r["attempt2"]) / 2 for r in rows])),
        "best_of_2_oracle": float(np.mean([r["attempt1"] or r["attempt2"] for r in rows])),
        "R_continuation": float(np.mean([(r["R_rep1"] + r["R_rep2"]) / 2 for r in rows])) if r_ok else None,
        "discordant_tasks": sum(r["discordant"] for r in rows),
        "cost_two_attempts": 2 * float(np.mean(list(cost.values()))),
        "cost_R": float(np.mean(list(r_cost.values()))) if r_cost else None,
    }
    return summary, rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    lines = ["# Complementarity of independent attempts", "",
             "Best-of-2 oracle versus one attempt and versus reject-once (R) at about the same budget. Task-level "
             "rates. The decision uses the development sets only.", "",
             "| Set | Role | Tasks | One attempt | Best-of-2 oracle | R (continuation) | Discordant tasks | "
             "Cost: 2 attempts | Cost: R |", "|---|---|---|---|---|---|---|---|---|"]
    all_rows, summaries = [], []
    for phase, role in SETS:
        s, rows = summarize(phase)
        summaries.append(s)
        all_rows += rows
        fmt = lambda x: "n/a" if x is None else f"{x:.3f}"
        lines.append(f"| {phase} | {role} | {s['tasks']} | {s['single_attempt']:.3f} | {s['best_of_2_oracle']:.3f} | "
                     f"{fmt(s['R_continuation'])} | {s['discordant_tasks']} | ${s['cost_two_attempts']:.3f} | "
                     f"{'n/a' if s['cost_R'] is None else '$' + format(s['cost_R'], '.3f')} |")
    lines += ["", "## Discordant tasks (one attempt solved it, the other did not) and what R did on them", ""]
    for r in all_rows:
        if r["discordant"]:
            ok = lambda v: "ok" if v else "--"
            lines.append(f"- {r['phase']}: `{r['task']}`: attempts {ok(r['attempt1'])}/{ok(r['attempt2'])}; "
                         f"R {ok(r['R_rep1'])}/{ok(r['R_rep2'])}")
    with (OUT / "complementarity.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(all_rows[0]))
        writer.writeheader()
        writer.writerows(all_rows)
    text = "\n".join(lines) + "\n"
    (OUT / "COMPLEMENTARITY.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
