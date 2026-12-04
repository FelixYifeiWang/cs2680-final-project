"""Task selection (run once, before any agent run) and the sanitized task loader.

Selection uses only the instance id, repository and the Verified difficulty label. The task files keep only the
fields the agent run needs; gold patches, test patches, FAIL_TO_PASS/PASS_TO_PASS and hints never leave this script.

    uv run python -m gate.tasks        # writes tasks/{dev,heldout,reserve}.json and tasks/SELECTION.md
"""

from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

from gate.common import ROOT

DATASET = "princeton-nlp/SWE-bench_Verified"
SPLIT = "test"
SEED = 2680
DEV_REPOS = ("pytest-dev/pytest", "psf/requests")   # dev is repository-disjoint from held-out (proposal)
STRATA = ("<15 min fix", "15 min - 1 hour", "1-4 hours")
DEV_QUOTA = (2, 3, 0)
HELDOUT_QUOTA = (8, 10, 2)
PILOT_QUOTA = (4, 5, 1)                            # the first held-out tasks of each stratum, in selection order
RESERVE_QUOTA = (4, 5, 1)
REPO_CAP = 6                                       # per repository, within held-out and within reserves
KEEP = ("instance_id", "repo", "base_commit", "problem_statement", "difficulty")
TASK_FIELDS = set(KEEP) | {"image_name", "set", "order", "pilot"}
TASK_DIR = ROOT / "tasks"


def image_name(instance_id: str) -> str:
    """mini-swe-agent's SWE-bench image rule (run/benchmarks/swebench.py)."""
    return f"docker.io/swebench/sweb.eval.x86_64.{instance_id.replace('__', '_1776_')}:latest".lower()


def _take(pool: list[dict], quota: tuple[int, ...], rng: random.Random, cap: int | None) -> list[dict]:
    picked: list[dict] = []
    repos: Counter = Counter()
    for stratum, count in zip(STRATA, quota):
        candidates = sorted((r for r in pool if r["difficulty"] == stratum), key=lambda r: r["instance_id"])
        rng.shuffle(candidates)
        for row in candidates:
            if sum(1 for p in picked if p["difficulty"] == stratum) == count:
                break
            if cap is not None and repos[row["repo"]] >= cap:
                continue
            picked.append(row)
            repos[row["repo"]] += 1
    return picked


def select(rows: list[dict]) -> dict[str, list[dict]]:
    """Deterministic selection from the dataset rows (dicts with at least KEEP fields)."""
    rng = random.Random(SEED)
    dev_pool = [r for r in rows if r["repo"] in DEV_REPOS]
    held_pool = [r for r in rows if r["repo"] not in DEV_REPOS and r["difficulty"] in STRATA]
    dev = _take(dev_pool, DEV_QUOTA, rng, None)
    heldout = _take(held_pool, HELDOUT_QUOTA, rng, REPO_CAP)
    chosen = {r["instance_id"] for r in heldout}
    reserve = _take([r for r in held_pool if r["instance_id"] not in chosen], RESERVE_QUOTA, rng, REPO_CAP)
    out = {}
    for name, picked in (("dev", dev), ("heldout", heldout), ("reserve", reserve)):
        tasks = []
        seen: Counter = Counter()
        for order, row in enumerate(picked):
            task = {k: row[k] for k in KEEP}
            task.update(image_name=image_name(row["instance_id"]), set=name, order=order)
            stratum = STRATA.index(row["difficulty"])
            task["pilot"] = name == "heldout" and seen[stratum] < PILOT_QUOTA[stratum]
            seen[stratum] += 1
            tasks.append(task)
        out[name] = tasks
    return out


def load_tasks(name: str, task_dir: Path = TASK_DIR) -> list[dict]:
    """The sanitized task list. Refuses files that carry any field beyond TASK_FIELDS."""
    tasks = json.loads((task_dir / f"{name}.json").read_text())
    for task in tasks:
        extra = set(task) - TASK_FIELDS
        if extra:
            raise ValueError(f"{name}.json carries fields the agent run must not see: {sorted(extra)}")
    return tasks


def main() -> None:
    from datasets import load_dataset

    ds = load_dataset(DATASET, split=SPLIT)
    rows = [{k: row[k] for k in KEEP} for row in ds]
    selected = select(rows)
    TASK_DIR.mkdir(exist_ok=True)
    lines = [
        "# Task selection",
        "",
        f"Dataset `{DATASET}` split `{SPLIT}` ({len(rows)} rows, fingerprint `{ds._fingerprint}`), seed {SEED}.",
        f"Dev: {sum(DEV_QUOTA)} tasks from {', '.join(DEV_REPOS)} (repository-disjoint from held-out), "
        f"quota {DEV_QUOTA} over {STRATA}.",
        f"Held-out: quota {HELDOUT_QUOTA}, at most {REPO_CAP} per repository; pilot = first {PILOT_QUOTA} per stratum.",
        f"Reserves: quota {RESERVE_QUOTA}, same cap; they replace held-out tasks whose image fails, same stratum, in order.",
        "Selected before any agent run. Only instance id, repository and difficulty were used.",
        "",
    ]
    for name, tasks in selected.items():
        (TASK_DIR / f"{name}.json").write_text(json.dumps(tasks, indent=1) + "\n")
        lines.append(f"## {name} ({len(tasks)})")
        lines.append("")
        for t in tasks:
            pilot = " (pilot)" if t["pilot"] else ""
            lines.append(f"- {t['order']:2d} `{t['instance_id']}` {t['repo']}, {t['difficulty']}{pilot}")
        lines.append("")
    (TASK_DIR / "SELECTION.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
