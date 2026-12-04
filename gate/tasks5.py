"""Task sets for v5 (decisions during coding), fixed before any v5 run.

    uv run python -m gate.tasks5       # writes tasks/{dev5,fresh5,fresh5b}.json and tasks/SELECTION5.md

dev5 is every task an earlier phase already ran (v1 dev and held-out, dev2, eval2). v5 asks a different question, so
these tasks are used only to screen and tune v5 policies. fresh5 is drawn like v1's held-out set (same difficulty
mix, twice the size) from Verified tasks that no phase has selected, reserves included.
"""

from __future__ import annotations

import json
import random

from gate.tasks import KEEP, STRATA, TASK_DIR, _take, image_name

SEED5 = 2682
SEED5B = 2683                 # fresh5b (DURING5.md amendment 4)
USED = ("dev", "heldout", "reserve", "dev2", "eval2")
DEV5_FROM = ("dev", "heldout", "dev2", "eval2")
FRESH5_QUOTA = (16, 20, 4)
FRESH5_REPO_CAP = 12


def used_ids() -> set[str]:
    return {t["instance_id"] for name in USED for t in json.loads((TASK_DIR / f"{name}.json").read_text())}


def dev5() -> list[dict]:
    tasks = [t for name in DEV5_FROM for t in json.loads((TASK_DIR / f"{name}.json").read_text())]
    return [{**t, "set": "dev5", "order": order, "pilot": False} for order, t in enumerate(tasks)]


def fresh5(rows: list[dict], exclude: set[str], seed: int = SEED5, name: str = "fresh5") -> list[dict]:
    rng = random.Random(seed)
    pool = [r for r in rows if r["instance_id"] not in exclude and r["difficulty"] in STRATA]
    picked = _take(pool, FRESH5_QUOTA, rng, FRESH5_REPO_CAP)
    return [{**{k: row[k] for k in KEEP}, "image_name": image_name(row["instance_id"]), "set": name,
             "order": order, "pilot": False} for order, row in enumerate(picked)]


def fresh5b(rows: list[dict], exclude: set[str]) -> list[dict]:
    """Amendment 4: 40 more fresh tasks, drawn exactly like fresh5 with the next seed, excluding fresh5 itself."""
    return fresh5(rows, exclude, seed=SEED5B, name="fresh5b")


def main() -> None:
    from datasets import load_dataset

    ds = load_dataset("princeton-nlp/SWE-bench_Verified", split="test")
    rows = [{k: row[k] for k in KEEP} for row in ds]
    exclude = used_ids()
    sets = {"dev5": dev5(), "fresh5": fresh5(rows, exclude)}
    sets["fresh5b"] = fresh5b(rows, exclude | {t["instance_id"] for t in sets["fresh5"]})
    assert not {t["instance_id"] for t in sets["fresh5"]} & exclude
    assert not {t["instance_id"] for t in sets["fresh5b"]} & (exclude | {t["instance_id"] for t in sets["fresh5"]})
    lines = ["# Task selection v5", "",
             f"Seed {SEED5}. Made before any v5 run, from instance id, repository and difficulty only.",
             f"- dev5: the {len(sets['dev5'])} tasks already run by v1 dev, v1 held-out, dev2 and eval2, in that "
             "order (orders 0-4, 5-24, 25-34, 35-54). Screening and tuning only.",
             f"- fresh5: Verified test split minus all {len(exclude)} previously selected tasks (reserves included) and "
             f"minus '>4 hours'; quota {FRESH5_QUOTA} over {STRATA}, at most {FRESH5_REPO_CAP} per repository.",
             f"- fresh5b (added by DURING5.md amendment 4, before any fresh run): drawn the same way with seed {SEED5B}, "
             "also excluding fresh5.", ""]
    for name, tasks in sets.items():
        (TASK_DIR / f"{name}.json").write_text(json.dumps(tasks, indent=1) + "\n")
        lines += [f"## {name} ({len(tasks)})", ""]
        lines += [f"- {t['order']:2d} `{t['instance_id']}` {t['repo']}, {t['difficulty']}" for t in tasks]
        lines.append("")
    (TASK_DIR / "SELECTION5.md").write_text("\n".join(lines))
    print("\n".join(lines[:8]))
    for name, tasks in sets.items():
        from collections import Counter
        print(name, len(tasks), dict(Counter(t["difficulty"] for t in tasks)), Counter(t["repo"] for t in tasks).most_common(4))


if __name__ == "__main__":
    main()
