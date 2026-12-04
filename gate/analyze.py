"""Task-level analysis of a phase (or several) from the ledger and the verdicts.

    uv run python -m gate.analyze --phase pilot --out results/analysis/pilot

Tasks are the independent units. Repeats are averaged within a task; repeated judge calls are averaged within a
state, then states within a task. Primary: D - C resolve rate per provider, with an exact paired sign-flip test over
tasks, a 95% task-level bootstrap interval, and Holm correction across the two providers. Everything else is an
estimate with a bootstrap interval only.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from gate.common import RESULTS, Ledger
from gate.decide import CONFIGS, TAU

PRIMARY = [("D-jev", "C-jev"), ("D-oai", "C-oai")]
SECONDARY = [("B-jev", "A"), ("B-oai", "A"), ("C-jev", "B-jev"), ("C-oai", "B-oai"), ("D-jev", "B-jev"),
             ("D-oai", "B-oai"), ("R", "A"), ("B-jev", "R"), ("B-oai", "R"), ("C-jev", "R"), ("C-oai", "R"),
             ("D-jev", "R"), ("D-oai", "R")]


# -- statistics -------------------------------------------------------------------------------------------------
def sign_flip_p(diffs: list[float], max_exact: int = 20, draws: int = 200_000, seed: int = 0) -> float:
    """Two-sided paired sign-flip permutation p-value for the mean of per-task differences."""
    d = np.asarray([x for x in diffs], dtype=float)
    if len(d) == 0 or np.all(d == 0):
        return 1.0
    observed = abs(d.mean())
    if len(d) <= max_exact:
        signs = np.array(list(itertools.product([1, -1], repeat=len(d))))
    else:
        signs = np.random.default_rng(seed).choice([1, -1], size=(draws, len(d)))
    means = np.abs((signs * d).mean(axis=1))
    return float((means >= observed - 1e-12).mean())


def bootstrap_ci(values: list[float], reps: int = 10_000, seed: int = 0, stat=np.mean) -> tuple[float, float]:
    v = np.asarray(values, dtype=float)
    if len(v) == 0:
        return (float("nan"), float("nan"))
    idx = np.random.default_rng(seed).integers(0, len(v), size=(reps, len(v)))
    stats = np.array([stat(v[i]) for i in idx])
    return float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5))


def holm(pvalues: list[float]) -> list[float]:
    order = np.argsort(pvalues)
    adjusted, running = [0.0] * len(pvalues), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(pvalues) - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def auroc(scores: list[float], labels: list[bool]) -> float:
    pos = [s for s, l in zip(scores, labels) if l]
    neg = [s for s, l in zip(scores, labels) if not l]
    if not pos or not neg:
        return float("nan")
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def clustered_auroc_ci(rows: list[tuple[str, float, bool]], reps: int = 2000, seed: int = 0) -> tuple[float, float]:
    """rows: (task, score, label). Resamples tasks, keeping each task's states together."""
    by_task = defaultdict(list)
    for task, score, label in rows:
        by_task[task].append((score, label))
    tasks = sorted(by_task)
    rng, stats = np.random.default_rng(seed), []
    for _ in range(reps):
        pick = rng.choice(len(tasks), size=len(tasks))
        sample = [x for i in pick for x in by_task[tasks[i]]]
        value = auroc([s for s, _ in sample], [l for _, l in sample])
        if not np.isnan(value):
            stats.append(value)
    if not stats:
        return float("nan"), float("nan")
    return float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5))


# -- loading ----------------------------------------------------------------------------------------------------
def load(phases: list[str]) -> tuple[list[dict], dict]:
    records, verdicts = [], {}
    for phase in phases:
        records += Ledger(RESULTS / "raw" / phase / "ledger.jsonl").read()
        for v in Ledger(RESULTS / "eval" / phase / "verdicts.jsonl").read():
            if v["status"] in ("graded", "empty"):
                verdicts[(v["instance_id"], v["patch_sha"])] = v["resolved"]
    return records, verdicts


def run_table(records: list[dict], verdicts: dict) -> list[dict]:
    prefixes = {r["unit"]: r for r in records if r["kind"] == "prefix"}
    rows = []
    for r in records:
        if r["kind"] != "branch" or r["unit"] not in prefixes:
            continue
        p = prefixes[r["unit"]]
        events = r.get("gate_events", [])
        first_continue = next((e for e in events if e.get("accept") is False), None)
        rows.append({
            "unit": r["unit"], "task": r["task"], "repeat": r["repeat"], "config": r["config"],
            "resolved": verdicts.get((r["task"], r.get("final_sha"))),
            "checkpoint_resolved": verdicts.get((r["task"], p["submission_sha"])),
            "continued": first_continue is not None, "fallback": bool(r.get("fallback")),
            "error": r.get("exit_status") == "BranchError",
            "policy_cost": p.get("api_cost", 0.0) + r.get("api_cost", 0.0),
            "decision_cost": r.get("decision_cost", 0.0),
            "policy_time": p.get("t_model", 0.0) + p.get("t_cmd", 0.0)
                           + r.get("t_model", 0.0) + r.get("t_cmd", 0.0) + r.get("t_gate", 0.0),
            "gate_time": r.get("t_gate", 0.0),
            "checks": ",".join(e.get("check", "") for e in events if e.get("check")),
            "tests_after_last_edit": next((e.get("tests_after_last_edit") for e in events
                                           if "tests_after_last_edit" in e), None),
        })
    return rows


def task_means(rows: list[dict], field: str) -> dict[str, dict[str, float]]:
    """{config: {task: mean over repeats}} for rows whose field is known."""
    acc = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row[field] is not None and not row["error"]:
            acc[row["config"]][row["task"]].append(float(row[field]))
    return {c: {t: float(np.mean(v)) for t, v in tasks.items()} for c, tasks in acc.items()}


def contrast(means: dict, a: str, b: str) -> dict:
    tasks = sorted(set(means.get(a, {})) & set(means.get(b, {})))
    diffs = [means[a][t] - means[b][t] for t in tasks]
    lo, hi = bootstrap_ci(diffs)
    return {"contrast": f"{a} - {b}", "tasks": len(tasks), "mean_diff": float(np.mean(diffs)) if diffs else float("nan"),
            "ci_low": lo, "ci_high": hi, "p_signflip": sign_flip_p(diffs), "diffs": dict(zip(tasks, diffs))}


# -- replay -----------------------------------------------------------------------------------------------------
def replay_table(records: list[dict], verdicts: dict) -> list[dict]:
    prefixes = {r["unit"]: r for r in records if r["kind"] == "prefix"}
    rows = []
    for r in records:
        if r["kind"] != "replay":
            continue
        label = verdicts.get((r["task"], prefixes[r["unit"]]["submission_sha"]))
        for pname, out in r["providers"].items():
            n = len(out["ready_none"])
            choice_seq = [c["choice"] for c in out["choice"]] or [r["options"][0]] * n
            per_repeat = {
                "B": out["ready_none"],
                "C": out["ready_with"][r["rule"]],
                "D": [out["ready_with"][choice_seq[i]][i] for i in range(n)],
            }
            row = {"unit": r["unit"], "task": r["task"], "provider": pname, "label": label,
                   "options": len(r["options"]), "rule": r["rule"],
                   "tests_after_last_edit": r["tests_after_last_edit"]}
            for arm, values in per_repeat.items():
                row[f"p_{arm}"] = float(np.mean(values))
                row[f"acc_{arm}"] = None if label is None else float(np.mean([(v >= TAU[pname]) == label for v in values]))
            # best check for this state: the one whose judgment is most often right
            if label is not None:
                per_check = {name: float(np.mean([(v >= TAU[pname]) == label for v in vals]))
                             for name, vals in out["ready_with"].items()}
                row["acc_oracle"] = max(per_check.values())
                row["regret_C"] = row["acc_oracle"] - row["acc_C"]
                row["regret_D"] = row["acc_oracle"] - row["acc_D"]
            choices = [c["choice"] for c in out["choice"]]
            row["d_agrees_with_rule"] = float(np.mean([c == r["rule"] for c in choices])) if choices else None
            rows.append(row)
    return rows


# -- report -----------------------------------------------------------------------------------------------------
def fmt(x, digits=3):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{digits}f}"


def report(phases: list[str], out: Path) -> str:
    records, verdicts = load(phases)
    rows = run_table(records, verdicts)
    out.mkdir(parents=True, exist_ok=True)
    if rows:
        with (out / "runs.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    resolved = task_means(rows, "resolved")
    cost, time_ = task_means(rows, "policy_cost"), task_means(rows, "policy_time")
    lines = [f"# Analysis: {', '.join(phases)}", "",
             f"Runs: {len(rows)}; tasks: {len({r['task'] for r in rows})}; ungraded runs: "
             f"{sum(1 for r in rows if r['resolved'] is None)}; branch errors: {sum(r['error'] for r in rows)}.", "",
             "## Per configuration (task-level means; tasks are the units)", "",
             "| Config | Tasks | Resolve rate | Cost $/run (median, p90) | Time s/run (median, p90) | Continued | Fallback |",
             "|---|---|---|---|---|---|---|"]
    for c in CONFIGS:
        cr = [r for r in rows if r["config"] == c and not r["error"]]
        if not cr:
            continue
        costs, times = [r["policy_cost"] for r in cr], [r["policy_time"] for r in cr]
        lines.append(f"| {c} | {len(resolved.get(c, {}))} | {fmt(np.mean(list(resolved.get(c, {}).values())) if resolved.get(c) else None)} "
                     f"| {fmt(np.mean(list(cost[c].values())))} ({fmt(np.median(costs))}, {fmt(np.percentile(costs, 90))}) "
                     f"| {fmt(np.mean(list(time_[c].values())), 0)} ({fmt(np.median(times), 0)}, {fmt(np.percentile(times, 90), 0)}) "
                     f"| {sum(r['continued'] for r in cr)}/{len(cr)} | {sum(r['fallback'] for r in cr)} |")
    primary = [contrast(resolved, a, b) for a, b in PRIMARY]
    adjusted = holm([p["p_signflip"] for p in primary])
    lines += ["", "## Primary: D - C resolve rate, per provider", "",
              "| Contrast | Tasks | Mean diff | 95% CI (task bootstrap) | Sign-flip p | Holm p |", "|---|---|---|---|---|---|"]
    for p, adj in zip(primary, adjusted):
        lines.append(f"| {p['contrast']} | {p['tasks']} | {fmt(p['mean_diff'])} | [{fmt(p['ci_low'])}, {fmt(p['ci_high'])}] "
                     f"| {fmt(p['p_signflip'])} | {fmt(adj)} |")
    if all(p["tasks"] for p in primary):
        common = sorted(set(primary[0]["diffs"]) & set(primary[1]["diffs"]))
        dd = [primary[0]["diffs"][t] - primary[1]["diffs"][t] for t in common]
        lo, hi = bootstrap_ci(dd)
        lines.append(f"\nCross-provider difference (D-C)jev - (D-C)oai: {fmt(float(np.mean(dd)) if dd else None)} "
                     f"[{fmt(lo)}, {fmt(hi)}] over {len(common)} tasks (estimate only).")
    lines += ["", "## Secondary contrasts (estimates; no significance claims)", "",
              "| Contrast | Tasks | Resolve diff [95% CI] | Cost diff $ [95% CI] | Time diff s [95% CI] |", "|---|---|---|---|---|"]
    for a, b in SECONDARY:
        r_, c_, t_ = contrast(resolved, a, b), contrast(cost, a, b), contrast(time_, a, b)
        if r_["tasks"]:
            lines.append(f"| {a} - {b} | {r_['tasks']} | {fmt(r_['mean_diff'])} [{fmt(r_['ci_low'])}, {fmt(r_['ci_high'])}] "
                         f"| {fmt(c_['mean_diff'])} [{fmt(c_['ci_low'])}, {fmt(c_['ci_high'])}] "
                         f"| {fmt(t_['mean_diff'], 0)} [{fmt(t_['ci_low'], 0)}, {fmt(t_['ci_high'], 0)}] |")
    lines += ["", "## Continues against checkpoint labels (runs)", "",
              "| Config | Continued | Helpful (wrong to right) | Harmful (right to wrong) | Neutral |", "|---|---|---|---|---|"]
    for c in CONFIGS[1:]:
        cr = [r for r in rows if r["config"] == c and r["continued"] and r["resolved"] is not None
              and r["checkpoint_resolved"] is not None]
        helpful = sum(1 for r in cr if not r["checkpoint_resolved"] and r["resolved"])
        harmful = sum(1 for r in cr if r["checkpoint_resolved"] and not r["resolved"])
        lines.append(f"| {c} | {len(cr)} | {helpful} | {harmful} | {len(cr) - helpful - harmful} |")
    for flag in (True, False):
        sub = [r for r in rows if r["tests_after_last_edit"] is flag or r["config"] == "A"]
        units = {r["unit"] for r in rows if r["tests_after_last_edit"] is flag}
        sub = [r for r in sub if r["unit"] in units]
        means = task_means(sub, "resolved")
        parts = [f"{p['contrast']} {fmt(p['mean_diff'])} ({p['tasks']} tasks)"
                 for p in (contrast(means, a, b) for a, b in PRIMARY)]
        lines.append(f"\nBoundary, tests run after the last edit = {flag}: " + "; ".join(parts) + " (estimate only).")
    replay = replay_table(records, verdicts)
    if replay:
        with (out / "replay.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=sorted({k for r in replay for k in r}))
            writer.writeheader()
            writer.writerows(replay)
        lines += ["", "## Replay on identical saved states (decision level; research only)", "",
                  "| Provider | Arm | States | Accuracy at tau (task mean) | AUROC of P(ready) [95% CI, task-clustered] | Regret vs best check |",
                  "|---|---|---|---|---|---|"]
        for pname in sorted({r["provider"] for r in replay}):
            pr = [r for r in replay if r["provider"] == pname and r["label"] is not None]
            for arm in ("B", "C", "D"):
                acc = task_means([{"config": arm, "task": r["task"], "x": r[f"acc_{arm}"], "error": False} for r in pr], "x")
                a = auroc([r[f"p_{arm}"] for r in pr], [r["label"] for r in pr])
                lo, hi = clustered_auroc_ci([(r["task"], r[f"p_{arm}"], r["label"]) for r in pr])
                regret = "" if arm == "B" else fmt(float(np.mean([r[f"regret_{arm}"] for r in pr])) if pr else None)
                lines.append(f"| {pname} | {arm} | {len(pr)} | {fmt(np.mean(list(acc.get(arm, {}).values())) if acc.get(arm) else None)} "
                             f"| {fmt(a)} [{fmt(lo)}, {fmt(hi)}] | {regret} |")
            diffs = task_means([{"config": "d", "task": r["task"], "x": r["acc_D"] - r["acc_C"], "error": False}
                                for r in pr], "x").get("d", {})
            if diffs:
                lo, hi = bootstrap_ci(list(diffs.values()))
                lines.append(f"\n{pname}: replay D - C decision accuracy {fmt(float(np.mean(list(diffs.values()))))} "
                             f"[{fmt(lo)}, {fmt(hi)}], sign-flip p {fmt(sign_flip_p(list(diffs.values())))} over {len(diffs)} tasks.")
    text = "\n".join(lines) + "\n"
    (out / "REPORT.md").write_text(text)
    (out / "primary.json").write_text(json.dumps(primary, indent=1, default=float))
    return text


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", action="append", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    print(report(args.phase, Path(args.out)))


if __name__ == "__main__":
    main()
