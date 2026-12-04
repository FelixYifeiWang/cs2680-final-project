"""v5 offline screen: how often each in-loop decision point arises, and whether runs that hit it end unsolved.

    uv run python analysis/v5_decision_points.py [phase ...]

Reads saved trajectories and grader verdicts only (no API calls). For v1-v4 phases it uses the first-submission
runs (prefix states); for v5 phases it uses the full-run trajectories. Rules follow DURING5.md:
- failure routing: a visibly failed command, and whether the explicit environmental rule matches it;
- read more: an output longer than the 10,000-character display limit, and whether error lines fall in the part
  the template elides;
- stall: the same command 3 times, the same failing command 3 times in a row, or 15 commands without a source edit
  after the first edit.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gate.checks import commands_with_results, is_source_edit  # noqa: E402
from gate.during import failed  # noqa: E402

DISPLAY_LIMIT = 10000
ERROR_LINE_RE = re.compile(r"Traceback \(most recent call last\)|\b\w*Error\b|\bFAILED\b|\bfailed\b")
ENV_RE = re.compile(r"command not found|No module named|ModuleNotFoundError|Permission denied|timed out|"
                    r"Timeout|Killed|No space left|could not connect|Connection refused")
SUBMIT = "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"


def norm(command: str) -> str:
    return " ".join(command.split())


def run_points(messages: list[dict]) -> dict:
    commands = [c for c in commands_with_results(messages) if SUBMIT not in c["command"]]
    fails = [c for c in commands if failed(c)]
    long = [c for c in commands if len(c["output"]) >= DISPLAY_LIMIT]
    hidden_errors = [c for c in long if ERROR_LINE_RE.search(c["output"][5000:-5000])]
    seen: dict[str, int] = {}
    repeated = False
    for c in commands:
        seen[norm(c["command"])] = seen.get(norm(c["command"]), 0) + 1
        repeated |= seen[norm(c["command"])] >= 3
    same_fail_run = 0
    best_fail_run = 0
    for prev, c in zip([None] + commands, commands):
        same = prev is not None and failed(c) and failed(prev) and norm(prev["command"]) == norm(c["command"])
        same_fail_run = same_fail_run + 1 if same else (1 if failed(c) else 0)
        best_fail_run = max(best_fail_run, same_fail_run)
    edits = [i for i, c in enumerate(commands) if is_source_edit(c["command"])]
    gap = 0
    if edits:
        marks = edits + [len(commands)]
        gap = max(b - a - 1 for a, b in zip(marks, marks[1:]))
    return {
        "commands": len(commands), "failed": len(fails),
        "env_failed": sum(1 for c in fails if ENV_RE.search(c["output"])),
        "truncated": len(long), "truncated_hidden_errors": len(hidden_errors),
        "stall_repeat3": repeated, "stall_samefail3": best_fail_run >= 3, "stall_noedit15": gap >= 15,
    }


def load_runs(phase: str) -> list[dict]:
    raw = ROOT / "results" / "raw" / phase
    verdicts = {}
    vpath = ROOT / "results" / "eval" / phase / "verdicts.jsonl"
    if vpath.exists():
        for line in vpath.read_text().splitlines():
            v = json.loads(line)
            if v.get("status") in ("graded", "empty"):
                verdicts[(v["instance_id"], v["patch_sha"])] = v["resolved"]
    runs = []
    for line in (raw / "ledger.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["kind"] == "prefix" and r.get("state") and str(r.get("coder_model", "gpt-5.4-mini")).startswith("gpt-5.4-mini"):
            messages = json.loads((raw / r["state"]).read_text())["messages"]
            solved = verdicts.get((r["task"], r["submission_sha"]))
            runs.append({"phase": phase, "unit": r["unit"], "arm": "A", "solved": solved, **run_points(messages)})
        elif r["kind"] == "run" and r.get("exit_status") != "RunError":
            path = raw / "traj" / f"{r['unit']}__{r['arm']}.json"
            if path.exists():
                messages = json.loads(path.read_text())["messages"]
                solved = verdicts.get((r["task"], r.get("final_sha")))
                runs.append({"phase": phase, "unit": r["unit"], "arm": r["arm"], "solved": solved,
                             **run_points(messages)})
    return runs


def table(runs: list[dict]) -> str:
    graded = [r for r in runs if r["solved"] is not None]
    base = sum(r["solved"] for r in graded) / max(1, len(graded))
    rows = [("Any visibly failed command", lambda r: r["failed"] > 0),
            ("Failure matching the environmental rule", lambda r: r["env_failed"] > 0),
            ("Output over the display limit", lambda r: r["truncated"] > 0),
            ("Truncated output with error lines in the hidden middle", lambda r: r["truncated_hidden_errors"] > 0),
            ("Stall: same command 3 times", lambda r: r["stall_repeat3"]),
            ("Stall: same failing command 3 times in a row", lambda r: r["stall_samefail3"]),
            ("Stall: 15 commands without a source edit after the first", lambda r: r["stall_noedit15"]),
            ("Any stall signal", lambda r: r["stall_repeat3"] or r["stall_samefail3"] or r["stall_noedit15"])]
    out = [f"{len(runs)} runs ({len(graded)} graded), solve rate {base:.2f}.", "",
           "| Decision point | Runs with it | Share | Solve rate with | Solve rate without |", "|---|---|---|---|---|"]
    for name, pred in rows:
        hit = [r for r in graded if pred(r)]
        miss = [r for r in graded if not pred(r)]
        rate = lambda xs: f"{sum(r['solved'] for r in xs) / len(xs):.2f}" if xs else "n/a"
        out.append(f"| {name} | {len(hit)} | {len(hit) / max(1, len(graded)):.0%} | {rate(hit)} | {rate(miss)} |")
    events = {k: sum(r[k] for r in runs) for k in ("commands", "failed", "env_failed", "truncated",
                                                    "truncated_hidden_errors")}
    out += ["", "Events: " + ", ".join(f"{k} {v}" for k, v in events.items()) + "."]
    return "\n".join(out)


def main() -> None:
    phases = sys.argv[1:] or ["dev", "heldout", "dev2", "eval2"]
    runs = [r for p in phases for r in load_runs(p)]
    print(table(runs))


if __name__ == "__main__":
    main()
