"""Second task selection (v2), made before any v2 run. Disjoint from every v1 list (dev, held-out, reserves).

    uv run python -m gate.tasks2       # writes tasks/{dev2,eval2}.json and tasks/SELECTION2.md

dev2 screens new approaches; it leans to harder tasks so that wrong first submissions occur. eval2 is a fresh
evaluation set drawn exactly like v1's held-out set (same difficulty quota and repository cap).
"""

from __future__ import annotations

import json
import random

from gate.tasks import KEEP, REPO_CAP, STRATA, TASK_DIR, _take, image_name

SEED2 = 2681
DEV2_QUOTA = (2, 5, 3)
DEV2_REPO_CAP = 3
EVAL2_QUOTA = (8, 10, 2)
BOUNDARY = "difficulty: '<15 min fix' versus the two harder strata (pre-registered for v2)"


def used_ids() -> set[str]:
    return {t["instance_id"] for name in ("dev", "heldout", "reserve") for t in json.loads((TASK_DIR / f"{name}.json").read_text())}


def select2(rows: list[dict], exclude: set[str]) -> dict[str, list[dict]]:
    rng = random.Random(SEED2)
    pool = [r for r in rows if r["instance_id"] not in exclude and r["difficulty"] in STRATA]
    dev2 = _take(pool, DEV2_QUOTA, rng, DEV2_REPO_CAP)
    taken = {r["instance_id"] for r in dev2}
    eval2 = _take([r for r in pool if r["instance_id"] not in taken], EVAL2_QUOTA, rng, REPO_CAP)
    out = {}
    for name, picked in (("dev2", dev2), ("eval2", eval2)):
        out[name] = [{**{k: row[k] for k in KEEP}, "image_name": image_name(row["instance_id"]), "set": name,
                      "order": order, "pilot": False} for order, row in enumerate(picked)]
    return out


def main() -> None:
    from datasets import load_dataset

    ds = load_dataset("princeton-nlp/SWE-bench_Verified", split="test")
    rows = [{k: row[k] for k in KEEP} for row in ds]
    exclude = used_ids()
    selected = select2(rows, exclude)
    lines = ["# Task selection v2", "",
             f"Seed {SEED2}. Pool: Verified test split minus the {len(exclude)} v1 tasks (dev, held-out, reserves) "
             "and minus '>4 hours'. Selected before any v2 run, from instance id, repository and difficulty only.",
             f"dev2 (screening): quota {DEV2_QUOTA} over {STRATA}, at most {DEV2_REPO_CAP} per repository.",
             f"eval2 (fresh evaluation): quota {EVAL2_QUOTA}, at most {REPO_CAP} per repository, as v1 held-out.",
             f"Boundary condition: {BOUNDARY}.", ""]
    for name, tasks in selected.items():
        (TASK_DIR / f"{name}.json").write_text(json.dumps(tasks, indent=1) + "\n")
        lines += [f"## {name} ({len(tasks)})", ""]
        lines += [f"- {t['order']:2d} `{t['instance_id']}` {t['repo']}, {t['difficulty']}" for t in tasks]
        lines.append("")
    (TASK_DIR / "SELECTION2.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
