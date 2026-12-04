"""v3 screen: a stronger reviewer guiding the original coder (KS, RKS) versus the stronger model as the coder (AS).

    uv run python analysis/strong_review.py      # dev2 screen -> results/analysis/v3-screen/SCREEN.md

Reads only ledgers and grading verdicts. Tasks are the units (repeats averaged). Policy cost per run counts every
model call the policy makes: the prefix, the critic charged to the configuration, and the repair. The screening rule is
the one written in SCREEN3.md before any v3 run; this script applies it mechanically and prints the outcome.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gate.analyze import contrast, fmt, task_means  # noqa: E402
from gate.analyze2 import run_rows, verdict_turn_gap  # noqa: E402
from gate.common import RESULTS, Ledger  # noqa: E402
from gate.run2 import GLOBAL_CAP, spend_of  # noqa: E402

BASE_ARMS = ("A", "R", "R2", "K", "RK")
ARMS = BASE_ARMS + ("KS", "RKS", "AS")
CONTRASTS = [("KS", "K"), ("RKS", "RK"), ("KS", "R"), ("RKS", "R"), ("AS", "R"), ("KS", "R2"), ("RKS", "R2"),
             ("AS", "R2"), ("AS", "A"), ("KS", "A")]
MARGIN, STEP, EVAL_TASKS = 1.2, 0.10, 20       # SCREEN3.md


def verdicts_of(phases: list[str]) -> dict:
    out = {}
    for phase in phases:
        for v in Ledger(RESULTS / "eval" / phase / "verdicts.jsonl").read():
            if v["status"] in ("graded", "empty"):
                out[(v["instance_id"], v["patch_sha"])] = v["resolved"]
    return out


def rows_for(base: str, sr: str, sc: str, task_set: str) -> list[dict]:
    tasks = json.loads((ROOT / "tasks" / f"{task_set}.json").read_text())
    difficulty = {t["instance_id"]: t["difficulty"] for t in tasks}
    base_recs = Ledger(RESULTS / "raw" / base / "ledger.jsonl").read()
    verdicts = verdicts_of([base, sr, sc])
    rows = [r for r in run_rows(base_recs, verdicts, difficulty) if r["config"] in BASE_ARMS]
    # KS / RKS: the base phase's paused prefixes with the stronger critic's evidence and branches only
    prefixes = [r for r in base_recs if r["kind"] == "prefix"]
    sr_recs = [r for r in Ledger(RESULTS / "raw" / sr / "ledger.jsonl").read() if r["kind"] in ("evidence", "branch")]
    rows += [r for r in run_rows(prefixes + sr_recs, verdicts, difficulty) if r["config"] in ("KS", "RKS")]
    sc_rows = run_rows(Ledger(RESULTS / "raw" / sc / "ledger.jsonl").read(), verdicts, difficulty)
    rows += [{**r, "config": "AS"} for r in sc_rows if r["config"] == "A"]
    return rows


def critic_quality(base: str, sr: str, verdicts: dict) -> list[str]:
    """Objections by the original and the stronger critic on the same paused first submissions."""
    base_recs = Ledger(RESULTS / "raw" / base / "ledger.jsonl").read()
    label = {r["unit"]: verdicts.get((r["task"], r["submission_sha"])) for r in base_recs if r["kind"] == "prefix"}
    lines = ["| Critic | Reviews | Objects on wrong first submissions | Objects on correct ones | Cost per review | "
             "Time per review | Hit a limit |", "|---|---|---|---|---|---|---|"]
    for name, phase in (("gpt-5.4-mini (K, RK)", base), ("gpt-5.4 (KS, RKS)", sr)):
        ev = [r for r in Ledger(RESULTS / "raw" / phase / "ledger.jsonl").read()
              if r["kind"] == "evidence" and "error" not in r]
        if not ev:
            continue
        wrong = [e for e in ev if label.get(e["unit"]) is False]
        right = [e for e in ev if label.get(e["unit"]) is True]
        lines.append(f"| {name} | {len(ev)} | {sum(bool(e.get('objection')) for e in wrong)}/{len(wrong)} "
                     f"| {sum(bool(e.get('objection')) for e in right)}/{len(right)} "
                     f"| ${np.mean([e['critic_cost'] + verdict_turn_gap(e) for e in ev]):.3f} "
                     f"| {np.mean([e['critic_seconds'] for e in ev]):.0f} s "
                     f"| {sum(e.get('critic_exit') != 'Verdict' for e in ev)} |")
    return lines


def report(base: str, sr: str, sc: str, task_set: str, out: Path) -> str:
    rows = rows_for(base, sr, sc, task_set)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "runs.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    resolved, cost, time_ = task_means(rows, "resolved"), task_means(rows, "policy_cost"), task_means(rows, "policy_time")
    arms = [a for a in ARMS if resolved.get(a)]
    rate = {a: float(np.mean(list(resolved[a].values()))) for a in arms}
    mean_cost = {a: float(np.mean(list(cost[a].values()))) for a in arms}
    lines = [f"# v3 screen on {task_set}: stronger reviewer versus stronger coder", "",
             f"Phases: {base} (A, R, R2, K, RK), {sr} (KS, RKS), {sc} (AS). Runs {len(rows)}; ungraded "
             f"{sum(r['resolved'] is None for r in rows)}; branch errors {sum(r['error'] for r in rows)}. "
             "This is a development-set screen, not a held-out result.", "",
             "| Arm | Tasks | Resolve rate | Policy cost $/run | Policy time s/run | Returned | Helpful | Harmful |",
             "|---|---|---|---|---|---|---|---|"]
    harm = {}
    for a in arms:
        ar = [r for r in rows if r["config"] == a and not r["error"]]
        cont = [r for r in ar if r["continued"] and r["resolved"] is not None and r["checkpoint_resolved"] is not None]
        helpful = sum(1 for r in cont if not r["checkpoint_resolved"] and r["resolved"])
        harm[a] = sum(1 for r in cont if r["checkpoint_resolved"] and not r["resolved"])
        lines.append(f"| {a} | {len(resolved[a])} | {rate[a]:.3f} | {mean_cost[a]:.3f} | "
                     f"{np.mean(list(time_[a].values())):.0f} | {sum(r['continued'] for r in ar)}/{len(ar)} | "
                     f"{helpful if a != 'AS' else 'n/a'} | {harm[a] if a != 'AS' else 'n/a'} |")
    lines += ["", "## Contrasts (estimates only; tasks are units)", "",
              "| Contrast | Tasks | Resolve diff [95% CI] | Cost diff $/run |", "|---|---|---|---|"]
    for a, b in CONTRASTS:
        if a in arms and b in arms:
            c = contrast(resolved, a, b)
            lines.append(f"| {a} - {b} | {c['tasks']} | {fmt(c['mean_diff'])} [{fmt(c['ci_low'])}, {fmt(c['ci_high'])}] "
                         f"| {fmt(contrast(cost, a, b)['mean_diff'])} |")
    lines += ["", "## The two critics on the same paused first submissions", ""]
    lines += critic_quality(base, sr, verdicts_of([base, sr, sc]))
    # per-task outcomes
    tasks = sorted({r["task"] for r in rows})
    lines += ["", "## Per task (mean over repeats)", "", "| Task | " + " | ".join(arms) + " |",
              "|---|" + "---|" * len(arms)]
    for t in tasks:
        lines.append(f"| `{t}` | " + " | ".join(fmt(resolved[a].get(t), 2) for a in arms) + " |")
    # the screening rule (SCREEN3.md)
    # the budget as it stood when the screen decided: every phase except v4's later speed-* phases
    remaining = GLOBAL_CAP - sum(spend_of(r) for ledger in (RESULTS / "raw").glob("*/ledger.jsonl")
                                 if not ledger.parent.name.startswith("speed-") for r in Ledger(ledger).read())
    unit_base = mean_cost.get("A", 0.0) + (mean_cost.get("R", 0.0) - mean_cost.get("A", 0.0))   # A prefix + R repair
    lines += ["", "## Screening rule (SCREEN3.md)", "",
              f"R = {rate.get('R', float('nan')):.3f}; threshold {rate.get('R', float('nan')) + STEP:.3f}. "
              f"Remaining API budget at the time of the screen (before v4) ${remaining:.2f}.", ""]
    qualified = []
    for a in ("KS", "RKS", "AS"):
        if a not in arms:
            continue
        extra = mean_cost[a] - (mean_cost["A"] if a != "AS" else 0.0)       # what the arm adds on top of the A prefix
        est = {reps: EVAL_TASKS * reps * (unit_base + extra) for reps in (2, 1)}
        ok_rate = rate[a] >= rate["R"] + STEP - 1e-9
        ok_harm = a == "AS" or harm[a] <= 1
        reps = next((r for r in (2, 1) if est[r] * MARGIN <= remaining), None)
        lines.append(f"- {a}: rate {rate[a]:.3f} ({'meets' if ok_rate else 'below'} threshold); harmful returns "
                     f"{harm[a] if a != 'AS' else 'n/a'} ({'ok' if ok_harm else 'too many'}); eval3 estimate "
                     f"${est[2]:.2f} (2 repeats) / ${est[1]:.2f} (1 repeat), "
                     f"{'affordable at ' + str(reps) + ' repeat(s)' if reps else 'not affordable'}.")
        if ok_rate and ok_harm and reps:
            qualified.append((rate[a], -mean_cost[a], a, reps))
    if qualified:
        _, _, best, reps = max(qualified)
        lines.append(f"\n**Outcome: {best} advances to eval3 with {reps} repeat(s).**")
    else:
        lines.append("\n**Outcome: no arm meets the rule; v3 stops at the screen.**")
    text = "\n".join(lines) + "\n"
    (out / "SCREEN.md").write_text(text)
    return text


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="dev2")
    parser.add_argument("--sr", default="dev2-sr")
    parser.add_argument("--sc", default="dev2-sc")
    parser.add_argument("--set", default="dev2")
    parser.add_argument("--out", default=str(RESULTS / "analysis" / "v3-screen"))
    args = parser.parse_args()
    print(report(args.base, args.sr, args.sc, args.set, Path(args.out)))


if __name__ == "__main__":
    main()
