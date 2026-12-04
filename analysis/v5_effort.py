"""v5 analysis: solve rate, runtime and API cost per arm, and paired task-level comparisons (DURING5.md).

    uv run python analysis/v5_effort.py --phase v5-dev [--phase v5-dev-tau7] --out results/analysis/v5-dev

Units are tasks; repeats are averaged within a task. Solve-rate differences get a 95% task bootstrap and an exact
(or Monte Carlo) sign-flip p-value. Cost and runtime comparisons are ratios of task-mean totals with a task bootstrap.
Reads ledgers and grader verdicts only.
"""

from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gate.analyze import bootstrap_ci, holm, sign_flip_p  # noqa: E402

DELTA = 0.05          # pre-registered quality margin (solve rate)
HUNG = 170            # a model call this long hit the 180 s request cap


def verdict_map(lines: list[dict]) -> dict[tuple[str, str], bool]:
    """(task, patch sha) -> resolved. A grade wins; a patch with two harness errors (e.g. the 1800 s evaluation timeout
    twice) counts as unsolved, as SWE-bench counts error instances; one error is still pending a regrade."""
    graded, errors = {}, defaultdict(int)
    for v in lines:
        key = (v["instance_id"], v["patch_sha"])
        if v.get("status") in ("graded", "empty"):
            graded[key] = bool(v["resolved"])
        elif v.get("status") == "error":
            errors[key] += 1
    return {**{k: False for k, n in errors.items() if n >= 2}, **graded}


def load(phases: list[str]) -> list[dict]:
    rows = []
    for phase in phases:
        vpath = ROOT / "results" / "eval" / phase / "verdicts.jsonl"
        verdicts = verdict_map([json.loads(x) for x in vpath.read_text().splitlines()]) if vpath.exists() else {}
        for line in (ROOT / "results" / "raw" / phase / "ledger.jsonl").read_text().splitlines():
            r = json.loads(line)
            if r["kind"] != "run" or r.get("exit_status") == "RunError":
                continue
            solved = verdicts.get((r["task"], r["final_sha"])) if r.get("submitted") else False
            rows.append({"phase": phase, "task": r["task"], "repeat": r["repeat"], "arm": r["arm"], "solved": solved,
                         "cost": r["api_cost"], "decision_cost": r.get("decision_cost", 0.0), "wall": r["wall"],
                         "t_model": r["t_model"], "t_cmd": r["t_cmd"], "t_decide": r.get("t_decide", 0.0),
                         "calls": r["n_calls"], "high": r.get("high_share", 0.0), "exit": r["exit_status"],
                         "hung": sum(1 for s in r.get("call_seconds", []) if s >= HUNG),
                         "errors": r.get("decision_errors", 0),
                         "expanded": sum(1 for x in r.get("reads", []) if x.get("expanded")),
                         "reads": len(r.get("reads", []))})
    return rows


def task_means(rows: list[dict], field: str) -> dict[str, dict[str, float]]:
    """arm -> task -> mean of field over that task's repeats (graded rows only for 'solved')."""
    acc = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r[field] is None:
            continue
        acc[r["arm"]][r["task"]].append(float(r[field]))
    return {arm: {t: sum(v) / len(v) for t, v in tasks.items()} for arm, tasks in acc.items()}


def ratio_ci(x: list[float], y: list[float], reps: int = 10_000, seed: int = 0) -> tuple[float, float, float]:
    xa, ya = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    idx = np.random.default_rng(seed).integers(0, len(xa), size=(reps, len(xa)))
    ratios = xa[idx].sum(axis=1) / ya[idx].sum(axis=1)
    return float(xa.sum() / ya.sum()), float(np.percentile(ratios, 2.5)), float(np.percentile(ratios, 97.5))


def compare(rows: list[dict], a: str, b: str) -> dict:
    solved, cost, wall = (task_means(rows, f) for f in ("solved", "cost", "wall"))
    tasks = sorted(set(solved.get(a, {})) & set(solved.get(b, {})) & set(cost.get(a, {})) & set(cost.get(b, {})))
    if not tasks:
        return {}
    diffs = [solved[a][t] - solved[b][t] for t in tasks]
    lo, hi = bootstrap_ci(diffs)
    return {"a": a, "b": b, "tasks": len(tasks), "diff": float(np.mean(diffs)), "lo": lo, "hi": hi,
            "p": sign_flip_p(diffs), "wins": sum(d > 0 for d in diffs), "losses": sum(d < 0 for d in diffs),
            "cost_ratio": ratio_ci([cost[a][t] for t in tasks], [cost[b][t] for t in tasks]),
            "wall_ratio": ratio_ci([wall[a][t] for t in tasks], [wall[b][t] for t in tasks])}


def arm_table(rows: list[dict], arms: list[str]) -> list[str]:
    out = ["| Arm | Runs | Graded | Solve rate | Mean cost | Mean runtime (s) | Median runtime (s) | Calls | High share "
           "| Decision cost | Hung calls | Decision errors | Reads expanded |", "|" + "---|" * 13]
    for arm in arms:
        rs = [r for r in rows if r["arm"] == arm]
        if not rs:
            continue
        graded = [r for r in rs if r["solved"] is not None]
        rate = sum(r["solved"] for r in graded) / len(graded) if graded else float("nan")
        out.append(f"| {arm} | {len(rs)} | {len(graded)} | {rate:.3f} | ${st.mean(r['cost'] for r in rs):.4f} | "
                   f"{st.mean(r['wall'] for r in rs):.1f} | {st.median(r['wall'] for r in rs):.1f} | "
                   f"{st.mean(r['calls'] for r in rs):.1f} | {st.mean(r['high'] for r in rs):.2f} | "
                   f"${sum(r['decision_cost'] for r in rs):.4f} | {sum(r['hung'] for r in rs)} | "
                   f"{sum(r['errors'] for r in rs)} | {sum(r['expanded'] for r in rs)}/{sum(r['reads'] for r in rs)} |")
    return out


def compare_table(results: list[dict]) -> list[str]:
    out = ["| Comparison | Tasks | Solve-rate diff [95% CI] | p | Task wins/losses | Cost ratio [95% CI] "
           "| Runtime ratio [95% CI] |", "|---|---|---|---|---|---|---|"]
    for c in results:
        if not c:
            continue
        cr, wr = c["cost_ratio"], c["wall_ratio"]
        out.append(f"| {c['a']} vs {c['b']} | {c['tasks']} | {c['diff']:+.3f} [{c['lo']:+.3f}, {c['hi']:+.3f}] | "
                   f"{c['p']:.3f} | {c['wins']}/{c['losses']} | {cr[0]:.2f} [{cr[1]:.2f}, {cr[2]:.2f}] | "
                   f"{wr[0]:.2f} [{wr[1]:.2f}, {wr[2]:.2f}] |")
    return out


SWITCHES = ("RS", "JS", "OS")
MODEL_SWITCHES = ("JS", "OS")
RATIO_LOSS = 1.10     # the decision-model bar: losing on cost or runtime means a ratio above this


def benefit_a(vs_h: dict) -> bool:
    """(a) no worse than H within delta, and both cost and runtime ratios against H have upper bounds below 1."""
    return vs_h["lo"] > -DELTA and vs_h["cost_ratio"][2] < 1 and vs_h["wall_ratio"][2] < 1


def benefit_b(vs_l: dict, vs_h: dict) -> bool:
    """(b) solve rate above L with an interval above 0, at a cost below H's (cost-ratio upper bound below 1)."""
    return vs_l["lo"] > 0 and vs_h["cost_ratio"][2] < 1


def decision_bar(vs_rs: dict) -> bool:
    """A decision-model switch beats RS on solve rate, cost or runtime (interval) without losing on another by more
    than delta in solve rate or 10% in a ratio (point estimates)."""
    wins = vs_rs["lo"] > 0 or vs_rs["cost_ratio"][2] < 1 or vs_rs["wall_ratio"][2] < 1
    loses = vs_rs["diff"] < -DELTA or vs_rs["cost_ratio"][0] > RATIO_LOSS or vs_rs["wall_ratio"][0] > RATIO_LOSS
    return wins and not loses


def criteria_table(results: list[dict]) -> list[str]:
    """The fresh-task criteria of DURING5.md, with Holm-adjusted solve-rate p-values over the 8 primary comparisons."""
    by = {(c["a"], c["b"]): c for c in results if c}
    primary = [(s, ref) for s in SWITCHES for ref in ("H", "L")] + [(s, "RS") for s in MODEL_SWITCHES]
    present = [k for k in primary if k in by]
    adjusted = dict(zip(present, holm([by[k]["p"] for k in present]))) if present else {}
    yes = lambda ok: "yes" if ok else "no"
    out = ["| Arm | (a) no worse than H, cheaper and faster | (b) better than L, cheaper than H "
           "| Solve-rate p vs H (Holm) | Solve-rate p vs L (Holm) |", "|---|---|---|---|---|"]
    for s in SWITCHES:
        if (s, "H") in by and (s, "L") in by:
            out.append(f"| {s} | {yes(benefit_a(by[s, 'H']))} | {yes(benefit_b(by[s, 'L'], by[s, 'H']))} | "
                       f"{adjusted[s, 'H']:.3f} | {adjusted[s, 'L']:.3f} |")
    out += ["", "| Comparison | Passes the decision-model bar | Solve-rate p (Holm) |", "|---|---|---|"]
    for s in MODEL_SWITCHES:
        if (s, "RS") in by:
            out.append(f"| {s} vs RS | {yes(decision_bar(by[s, 'RS']))} | {adjusted[s, 'RS']:.3f} |")
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", action="append", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--pairs", default="H:L,M:L,H:M,RS:H,RS:L,JS:H,JS:L,OS:H,OS:L,JS:RS,OS:RS,RS:M,JS:M,OS:M")
    args = parser.parse_args()
    rows = load(args.phase)
    arms = [a for a in ("L", "M", "H", "RS", "JS", "OS", "JS7", "OS7", "RX", "JX", "OX")
            if any(r["arm"] == a for r in rows)]
    pairs = [tuple(p.split(":")) for p in args.pairs.split(",")]
    results = [compare(rows, a, b) for a, b in pairs if a in arms and b in arms]
    ungraded = sum(1 for r in rows if r["solved"] is None)
    lines = [f"# v5 results: {', '.join(args.phase)}", "",
             f"{len(rows)} runs; {ungraded} not yet graded. Tasks are the units; quality margin δ = {DELTA}.", "",
             "## Per arm", "", *arm_table(rows, arms), "", "## Paired comparisons (a vs b)", "",
             "Solve-rate diff = a − b (mean over tasks). Ratios are a / b of task-mean totals.", "",
             *compare_table(results), "", "## Pre-registered criteria (DURING5.md)", "",
             "Read on fresh tasks only; on dev they are screening numbers.", "", *criteria_table(results), ""]
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    (out / "REPORT.md").write_text("\n".join(lines))
    (out / "comparisons.json").write_text(json.dumps(results, indent=1))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
