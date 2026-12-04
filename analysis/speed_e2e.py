"""v4 end-to-end estimate (JUDGE4.md): how often each judgment's occasion arises per run, and what a judge call would
add to a run, from the saved trajectories (descriptive; no API calls).

    uv run python analysis/speed_e2e.py      # latencies: medians of first-attempt calls in the v4 call ledgers

Occasions per run, counted up to the first submission:
  readiness  one per submission (1 for A; R and gates see a second one)
  J1, J3     each command that runs Python (the stage-2 item filter, counting repeats)
  J2         those of them that exited non-zero
The agent's own time per run is its active time (model latency plus command runtime) and its model calls.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gate.checks import commands_with_results  # noqa: E402
from gate.common import RESULTS, Ledger  # noqa: E402
from gate.speed import ISOLATED_RE, PY_RE, SUBMIT, TRUNCATION_MARK  # noqa: E402

PHASES = ("dev", "dev2", "heldout", "eval2")


def per_run() -> list[dict]:
    rows = []
    for phase in PHASES:
        for p in Ledger(RESULTS / "raw" / phase / "ledger.jsonl").read():
            if p["kind"] != "prefix" or not p.get("submitted"):
                continue
            state = json.loads((RESULTS / "raw" / phase / p["state"]).read_text())
            cmds = [c for c in commands_with_results(state["messages"])
                    if PY_RE.search(c["command"]) and "pip install" not in c["command"] and SUBMIT not in c["command"]
                    and not ISOLATED_RE.search(c["command"])]
            tool_outputs = [m.get("content") or "" for m in state["messages"] if m.get("role") == "tool"]
            rows.append({"phase": phase, "unit": p["unit"], "python_cmds": len(cmds),
                         "failing_python_cmds": sum(1 for c in cmds if c["returncode"] not in (0, None)),
                         "truncated_outputs": sum(1 for t in tool_outputs if TRUNCATION_MARK in str(t)),
                         "agent_calls": p.get("n_calls", 0), "active_s": p.get("t_model", 0.0) + p.get("t_cmd", 0.0),
                         "model_s": p.get("t_model", 0.0)})
    return rows


def median_latency(phase: str, judgment: str) -> dict:
    calls = [c for c in Ledger(RESULTS / "raw" / phase / "ledger.jsonl").read() if c.get("judgment") == judgment
             and c.get("latency") is not None and c.get("attempts") == 1]
    return {j: float(np.median([c["latency"] for c in calls if c["judge"] == j]))
            for j in ("jev", "oai", "llm-none", "llm-med") if any(c["judge"] == j for c in calls)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ready-phase", default="speed-ready-dev", help="ledger of the readiness timing run")
    parser.add_argument("--j1-phase", default="speed-narrow-heldout", help="ledger of the J1 timing run")
    parser.add_argument("--out", default=str(RESULTS / "analysis" / "v4-e2e"))
    args = parser.parse_args()
    rows = per_run()
    med = lambda k: float(np.median([r[k] for r in rows]))          # noqa: E731
    mean = lambda k: float(np.mean([r[k] for r in rows]))           # noqa: E731
    model_per_call = float(np.median([r["model_s"] / r["agent_calls"] for r in rows if r["agent_calls"]]))
    lines = ["# v4 end-to-end: how often each judgment arises, and what a call adds to a run", "",
             f"{len(rows)} first-submission runs (v1 dev, v1 held-out, dev2, eval2), counted up to the first submission.",
             "", "| Per run | Mean | Median |", "|---|---|---|",
             "| Readiness occasions (submissions) | 1 | 1 |"]
    for key, name in (("python_cmds", "Python-running commands (J1, J3 occasions)"),
                      ("failing_python_cmds", "Failing Python-running commands (J2 occasions)"),
                      ("truncated_outputs", "Truncated outputs shown to the agent"),
                      ("agent_calls", "Agent model calls"), ("active_s", "Agent active time (s)")):
        lines.append(f"| {name} | {mean(key):.1f} | {med(key):.1f} |")
    lines += ["", f"Median agent model latency per call: {model_per_call:.2f} s.", ""]
    ready, j1 = median_latency(args.ready_phase, "ready"), median_latency(args.j1_phase, "j1")
    if ready and j1:
        lines += ["| Judge | Readiness, once per run: s (% of median active time) | "
                  "J1 on every Python command: s per run (%) |", "|---|---|---|"]
        for judge in ready:
            j1_seconds = mean("python_cmds") * j1[judge]
            lines.append(f"| {judge} | {ready[judge]:.2f} ({ready[judge] / med('active_s'):.1%}) | "
                         f"{j1_seconds:.1f} ({j1_seconds / med('active_s'):.1%}) |")
    text = "\n".join(lines) + "\n"
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "E2E.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
