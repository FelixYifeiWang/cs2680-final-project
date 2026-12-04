"""Headroom for choosing the final patch: first submission versus a revised one (read-only; verdicts only).

    uv run python analysis/selection_headroom.py      # writes results/analysis/selection-headroom/HEADROOM.md

For each revision arm, per unit: was the first patch correct, the revised patch correct, or both / neither? The
oracle picks a correct one whenever either is. Rates are task-level (repeats averaged). The go/no-go decision uses the
development sets only (v1 dev, dev2); held-out sets are listed afterwards for description and did not inform it.
"""

import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gate.common import Ledger  # noqa: E402

OUT = ROOT / "results/analysis/selection-headroom"
DEV, HELDOUT = ("dev", "dev2"), ("heldout", "eval2")


def table(phase):
    recs = Ledger(ROOT / f"results/raw/{phase}/ledger.jsonl").read()
    ver = {(v["instance_id"], v["patch_sha"]): v["resolved"] for v in Ledger(ROOT / f"results/eval/{phase}/verdicts.jsonl").read()
           if v["status"] in ("graded", "empty")}
    pre = {r["unit"]: r for r in recs if r["kind"] == "prefix"}
    first = {u: bool(ver.get((p["task"], p["submission_sha"]))) for u, p in pre.items()}
    finals = defaultdict(dict)
    for r in recs:
        if r["kind"] == "branch" and r.get("final_sha") and r["config"] != "A":
            finals[r["unit"]][r["config"]] = (r["final_sha"], bool(ver.get((r["task"], r["final_sha"]))))
    rows = []
    for c in sorted({c for f in finals.values() for c in f}):
        tasks = defaultdict(lambda: {"first": [], "revised": [], "oracle": []})
        counts = {"changed": 0, "first_ok_revised_bad": 0, "first_bad_revised_ok": 0, "both_ok": 0, "both_bad": 0}
        for u, p in pre.items():
            if c not in finals[u]:
                continue
            sha, rv = finals[u][c]
            f = first[u]
            counts["changed"] += sha != p["submission_sha"]
            key = ("both_ok" if f and rv else "first_ok_revised_bad" if f else "first_bad_revised_ok" if rv else "both_bad")
            counts[key] += 1
            t = tasks[p["task"]]
            t["first"].append(f); t["revised"].append(rv); t["oracle"].append(f or rv)
        rate = {k: float(np.mean([np.mean(t[k]) for t in tasks.values()])) for k in ("first", "revised", "oracle")}
        rows.append({"phase": phase, "arm": c, "units": sum(len(t["first"]) for t in tasks.values()), **counts, **rate,
                     "oracle_gain_over_best_fixed": rate["oracle"] - max(rate["first"], rate["revised"])})
    tasks = defaultdict(list)
    for u, p in pre.items():
        tasks[p["task"]].append(first[u] or any(v[1] for v in finals[u].values()))
    multi = float(np.mean([np.mean(v) for v in tasks.values()]))
    return rows, multi


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    lines = ["# Headroom for selecting the final patch (first versus revised)", "",
             "Oracle = pick whichever patch is correct when either is. Task-level rates (repeats averaged). Counts are "
             "units. The decision uses the development sets only; held-out sets are listed for description.", ""]
    all_rows = []
    for title, phases in (("Development sets (decision)", DEV), ("Held-out sets (description only)", HELDOUT)):
        lines += [f"## {title}", "",
                  "| Set | Arm | Units | Patch changed | First ok, revised wrong | First wrong, revised ok | First | Revised | Oracle | Oracle - best fixed |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for phase in phases:
            rows, multi = table(phase)
            all_rows += rows
            for r in rows:
                lines.append(f"| {phase} | {r['arm']} | {r['units']} | {r['changed']} | {r['first_ok_revised_bad']} | "
                             f"{r['first_bad_revised_ok']} | {r['first']:.3f} | {r['revised']:.3f} | {r['oracle']:.3f} | "
                             f"{r['oracle_gain_over_best_fixed']:+.3f} |")
            lines.append(f"| {phase} | oracle over first + every revised candidate | | | | | | | {multi:.3f} | |")
        lines.append("")
    with (OUT / "headroom.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(all_rows[0]))
        writer.writeheader()
        writer.writerows(all_rows)
    text = "\n".join(lines) + "\n"
    (OUT / "HEADROOM.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
