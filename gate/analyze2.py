"""Task-level analysis for v2 phases (same statistics as gate.analyze: tasks are the units, repeats averaged).

    uv run python -m gate.analyze2 --phase eval2 --set eval2 --out results/analysis/eval2

Policy cost = prefix + branch coding tokens + the shared evidence charged to the configuration (critic tokens for
K/K0/E2/F). Policy time = prefix + branch active time + charged evidence time (critic, probe verification, tests).
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np

from gate.analyze import bootstrap_ci, contrast, fmt, holm, sign_flip_p, task_means
from gate.common import RESULTS, ROOT, Ledger

CONFIGS = ("A", "R", "R2", "K", "K0", "RK", "E2", "X", "F", "FR")
# Pre-registered in FREEZE2.md before eval2 ran; edit only there and here together, before the run.
PRIMARY = [("K", "A"), ("RK", "R"), ("FR", "R")]
SECONDARY = [("R", "A"), ("R2", "R"), ("K", "K0"), ("K", "R"), ("RK", "A"), ("FR", "A"), ("E2", "A"), ("E2", "R"),
             ("K0", "A"), ("R2", "A"), ("X", "A"), ("F", "A"), ("F", "E2")]
EASY = "<15 min fix"


def load(phases: list[str]):
    records, verdicts = [], {}
    for phase in phases:
        records += Ledger(RESULTS / "raw" / phase / "ledger.jsonl").read()
        for v in Ledger(RESULTS / "eval" / phase / "verdicts.jsonl").read():
            if v["status"] in ("graded", "empty"):
                verdicts[(v["instance_id"], v["patch_sha"])] = v["resolved"]
    return records, verdicts


def verdict_turn_gap(ev: dict) -> float:
    """Critic dollars missing from evidence written before v3: its final verdict turn was left out of critic_cost,
    while mini-swe-agent's own counter (critic_mini_cost) includes it. Zero for corrected records."""
    return max(0.0, (ev.get("critic_mini_cost") or 0.0) - (ev.get("critic_cost") or 0.0))


def run_rows(records: list[dict], verdicts: dict, difficulty: dict) -> list[dict]:
    prefixes = {r["unit"]: r for r in records if r["kind"] == "prefix"}
    evidence = {r["unit"]: r for r in records if r["kind"] == "evidence"}
    rows = []
    for r in records:
        if r["kind"] != "branch" or r["unit"] not in prefixes:
            continue
        p, ev = prefixes[r["unit"]], evidence.get(r["unit"], {})
        events = r.get("gate_events", [])
        rows.append({
            "unit": r["unit"], "task": r["task"], "repeat": r["repeat"], "config": r["config"],
            "difficulty": difficulty.get(r["task"], ""),
            "resolved": verdicts.get((r["task"], r.get("final_sha"))),
            "checkpoint_resolved": verdicts.get((r["task"], p["submission_sha"])),
            "continued": any(e.get("accept") is False for e in events),
            "fallback": bool(r.get("fallback")), "error": r.get("exit_status") == "BranchError",
            "policy_cost": p.get("api_cost", 0.0) + r.get("api_cost", 0.0) + r.get("charged_cost", 0.0)
                           + (verdict_turn_gap(ev) if r.get("charged_cost") else 0.0),
            "policy_time": p.get("t_model", 0.0) + p.get("t_cmd", 0.0) + r.get("t_model", 0.0) + r.get("t_cmd", 0.0)
                           + r.get("t_gate", 0.0) + r.get("charged_seconds", 0.0),
            "objection": ev.get("objection"), "verified": len(ev.get("verified") or []),
            "x_regression": bool((ev.get("x") or {}).get("regressions")),
        })
    return rows


def report(phases: list[str], task_set: str, out: Path) -> str:
    records, verdicts = load(phases)
    tasks = json.loads((ROOT / "tasks" / f"{task_set}.json").read_text())
    difficulty = {t["instance_id"]: t["difficulty"] for t in tasks}
    rows = run_rows(records, verdicts, difficulty)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "runs.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    configs = [c for c in CONFIGS if any(r["config"] == c for r in rows)]
    resolved, cost, time_ = task_means(rows, "resolved"), task_means(rows, "policy_cost"), task_means(rows, "policy_time")
    lines = [f"# Analysis: {', '.join(phases)} ({task_set})", "",
             f"Runs {len(rows)}; tasks {len({r['task'] for r in rows})}; ungraded {sum(r['resolved'] is None for r in rows)}; "
             f"branch errors {sum(r['error'] for r in rows)}.", "",
             "| Config | Tasks | Resolve rate | Policy cost $/run (median, p90) | Policy time s/run (median, p90) | Returned to agent | Fallback |",
             "|---|---|---|---|---|---|---|"]
    for c in configs:
        cr = [r for r in rows if r["config"] == c and not r["error"]]
        costs, times = [r["policy_cost"] for r in cr], [r["policy_time"] for r in cr]
        lines.append(f"| {c} | {len(resolved.get(c, {}))} | {fmt(np.mean(list(resolved[c].values())) if resolved.get(c) else None)} "
                     f"| {fmt(np.mean(list(cost[c].values())))} ({fmt(np.median(costs))}, {fmt(np.percentile(costs, 90))}) "
                     f"| {fmt(np.mean(list(time_[c].values())), 0)} ({fmt(np.median(times), 0)}, {fmt(np.percentile(times, 90), 0)}) "
                     f"| {sum(r['continued'] for r in cr)}/{len(cr)} | {sum(r['fallback'] for r in cr)} |")
    primary = [contrast(resolved, a, b) for a, b in PRIMARY if a in configs and b in configs]
    adjusted = holm([p["p_signflip"] for p in primary]) if primary else []
    lines += ["", "## Primary contrasts (resolve rate; tasks are units)", "",
              "| Contrast | Tasks | Mean diff | 95% CI | Sign-flip p | Holm p |", "|---|---|---|---|---|---|"]
    for p, adj in zip(primary, adjusted):
        lines.append(f"| {p['contrast']} | {p['tasks']} | {fmt(p['mean_diff'])} | [{fmt(p['ci_low'])}, {fmt(p['ci_high'])}] "
                     f"| {fmt(p['p_signflip'])} | {fmt(adj)} |")
    lines += ["", "## Secondary contrasts and ablations (estimates only)", "",
              "| Contrast | Tasks | Resolve diff [95% CI] | Cost diff $ [95% CI] | Time diff s [95% CI] |", "|---|---|---|---|---|"]
    for a, b in SECONDARY:
        if a in configs and b in configs:
            r_, c_, t_ = contrast(resolved, a, b), contrast(cost, a, b), contrast(time_, a, b)
            lines.append(f"| {a} - {b} | {r_['tasks']} | {fmt(r_['mean_diff'])} [{fmt(r_['ci_low'])}, {fmt(r_['ci_high'])}] "
                         f"| {fmt(c_['mean_diff'])} [{fmt(c_['ci_low'])}, {fmt(c_['ci_high'])}] "
                         f"| {fmt(t_['mean_diff'], 0)} [{fmt(t_['ci_low'], 0)}, {fmt(t_['ci_high'], 0)}] |")
    # evidence quality against graded checkpoints
    prefixes = {r["unit"]: r for r in records if r["kind"] == "prefix"}
    label = {u: verdicts.get((p["task"], p["submission_sha"])) for u, p in prefixes.items()}
    ev = [r for r in records if r["kind"] == "evidence" and "error" not in r]
    def rate(key, flag):
        sub = [e for e in ev if label.get(e["unit"]) is flag]
        return f"{sum(1 for e in sub if key(e))}/{len(sub)}"
    probe_classes = Counter(p["class"] for e in ev for p in e.get("probes", []))
    lines += ["", "## Evidence quality against graded first submissions", "",
              "| Signal | On wrong first submissions | On correct first submissions |", "|---|---|---|",
              f"| Critic objects (K, K0) | {rate(lambda e: e.get('objection'), False)} | {rate(lambda e: e.get('objection'), True)} |",
              f"| Verified failing probe (E2, F) | {rate(lambda e: e.get('verified'), False)} | {rate(lambda e: e.get('verified'), True)} |",
              f"| Existing-test regression (X) | {rate(lambda e: (e.get('x') or {}).get('regressions'), False)} | {rate(lambda e: (e.get('x') or {}).get('regressions'), True)} |",
              "", f"Critic's failing probes after re-running on clean clones: {dict(probe_classes)}. "
              f"Critic modified its clone's deliverable in {sum(1 for e in ev if e.get('critic_mutated'))}/{len(ev)} reviews "
              f"(its verdict then judged a changed patch; the agent's patch was never touched). "
              f"Evidence errors: {sum(1 for r in records if r['kind'] == 'evidence' and 'error' in r)}.",
              f"Critic cost per review ${np.mean([e['critic_cost'] + verdict_turn_gap(e) for e in ev]) if ev else 0:.3f}, time "
              f"{np.mean([e['critic_seconds'] for e in ev]) if ev else 0:.0f} s; verification "
              f"{np.mean([e.get('verify_seconds', 0) for e in ev]) if ev else 0:.0f} s; differential tests "
              f"{np.mean([e.get('x_seconds', 0) for e in ev]) if ev else 0:.0f} s."]
    lines += ["", "## Returns to the agent against checkpoint labels (runs)", "",
              "| Config | Returned | Helpful (wrong to right) | Harmful (right to wrong) | Neutral |", "|---|---|---|---|---|"]
    for c in configs[1:]:
        cr = [r for r in rows if r["config"] == c and r["continued"] and r["resolved"] is not None
              and r["checkpoint_resolved"] is not None]
        helpful = sum(1 for r in cr if not r["checkpoint_resolved"] and r["resolved"])
        harmful = sum(1 for r in cr if r["checkpoint_resolved"] and not r["resolved"])
        lines.append(f"| {c} | {len(cr)} | {helpful} | {harmful} | {len(cr) - helpful - harmful} |")
    lines += ["", f"## Boundary condition: difficulty ({EASY} versus harder)", ""]
    for easy in (True, False):
        sub = [r for r in rows if (r["difficulty"] == EASY) is easy]
        means = task_means(sub, "resolved")
        parts = [f"{c} {fmt(np.mean(list(means[c].values())))}" for c in configs if means.get(c)]
        diffs = [f"{a}-{b} {fmt(contrast(means, a, b)['mean_diff'])}" for a, b in PRIMARY if a in means and b in means]
        lines.append(f"- {'easy' if easy else 'harder'} ({len({r['task'] for r in sub})} tasks): " + ", ".join(parts)
                     + "; " + ", ".join(diffs))
    text = "\n".join(lines) + "\n"
    (out / "REPORT.md").write_text(text)
    (out / "primary.json").write_text(json.dumps(primary, indent=1, default=float))
    return text


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", action="append", required=True)
    parser.add_argument("--set", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    print(report(args.phase, args.set, Path(args.out)))


if __name__ == "__main__":
    main()
