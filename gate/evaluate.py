"""Grading, as a separate process: the SWE-bench harness on every distinct submitted patch of a phase.

    uv run python -m gate.evaluate --phase dev --workers 8

Grades every final patch and every checkpoint (each submission a gate saw). Writes
results/eval/<phase>/verdicts.jsonl with {"instance_id", "patch_sha", "resolved", "status"}. The analysis reads only
these verdicts. Harness logs stay under results/eval/<phase>/logs for diagnosis, and never feed the agent or gates.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from collections import defaultdict

from gate.common import RESULTS, Ledger, sha

# swebench 5.0.2 grades from the new-format dataset (image, eval_script, log_parser columns). For all 35 selected
# tasks it has the same base commits and the same images the agent ran in (checked 2026-12-03).
DATASET = "SWE-bench/SWE-bench_Verified"
EMPTY = sha("")


def needed(records: list[dict]) -> set[tuple[str, str]]:
    pairs = set()
    for r in records:
        if r["kind"] == "prefix":
            pairs.add((r["task"], r["submission_sha"]))
        elif r["kind"] == "run" and r.get("final_sha"):           # v5: one full run per (task, repeat, arm)
            pairs.add((r["task"], r["final_sha"]))
        elif r["kind"] == "branch" and r.get("final_sha"):
            pairs.add((r["task"], r["final_sha"]))
            pairs.update((r["task"], s) for s in r.get("submissions", []))
            pairs.update((r["task"], e["submission_sha"]) for e in r.get("gate_events", []) if e.get("submission_sha"))
    return pairs


def slots(pairs: list[tuple[str, str]]) -> list[list[tuple[str, str]]]:
    """The harness grades one patch per instance per run, so the k-th distinct patch of each instance goes in run k."""
    by_task = defaultdict(list)
    for task, digest in sorted(pairs):
        by_task[task].append(digest)
    out = []
    for task, digests in by_task.items():
        for k, digest in enumerate(digests):
            while len(out) <= k:
                out.append([])
            out[k].append((task, digest))
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    phase_dir = RESULTS / "raw" / args.phase
    out_dir = RESULTS / "eval" / args.phase
    out_dir.mkdir(parents=True, exist_ok=True)
    verdicts = Ledger(out_dir / "verdicts.jsonl")
    graded = {(v["instance_id"], v["patch_sha"]) for v in verdicts.read() if v["status"] in ("graded", "empty")}
    todo = sorted(needed(Ledger(phase_dir / "ledger.jsonl").read()) - graded)
    for task, digest in [p for p in todo if p[1] == EMPTY]:
        verdicts.write({"instance_id": task, "patch_sha": digest, "resolved": False, "status": "empty"})
    todo = [p for p in todo if p[1] != EMPTY]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for k, group in enumerate(slots(todo)):
        model = f"gate-{args.phase}-s{k}"
        run_id = f"{args.phase}-{stamp}-s{k}"
        preds = [{"instance_id": task, "model_name_or_path": model,
                  "model_patch": (phase_dir / "patches" / f"{digest}.diff").read_text()} for task, digest in group]
        preds_path = out_dir / f"preds-{run_id}.json"
        preds_path.write_text(json.dumps(preds))
        cmd = [sys.executable, "-m", "swebench.harness.run_evaluation", "-d", DATASET, "-s", "test",
               "-p", str(preds_path), "-id", run_id, "--max_workers", str(args.workers), "-t", "1800",
               "--report_dir", str(out_dir / "reports")]
        print(f"grading slot {k}: {len(group)} patches", flush=True)
        subprocess.run(cmd, cwd=out_dir, check=False)
        report_path = out_dir / "reports" / f"{model}.{run_id}.json"
        report = json.loads(report_path.read_text()) if report_path.exists() else {}
        resolved, unresolved = set(report.get("resolved_ids", [])), set(report.get("unresolved_ids", []))
        for task, digest in group:
            if task in resolved or task in unresolved:
                verdicts.write({"instance_id": task, "patch_sha": digest, "resolved": task in resolved,
                                "status": "graded", "run_id": run_id})
            else:                                    # harness error or infrastructure failure: grade again later
                verdicts.write({"instance_id": task, "patch_sha": digest, "resolved": None,
                                "status": "error", "run_id": run_id})
    print(f"verdicts in {verdicts.path}")


if __name__ == "__main__":
    main()
