"""v4 supplement: per-class rates (sensitivity on "yes" items, specificity on "no" items) at the frozen thresholds.

    uv run python analysis/speed_rates.py

Added after the held-out run because J2 and J3 each had a single "yes" item on held-out. With one positive, a
task-clustered bootstrap of balanced accuracy only resamples whether that one task is present, so its interval says
nothing about sensitivity. Counts are calls (each judge answered every item twice on held-out, three times on dev).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gate.common import RESULTS, Ledger  # noqa: E402

SETS = (("dev", "narrow-dev.jsonl", "speed-narrow-dev"), ("held-out", "narrow-heldout.jsonl", "speed-narrow-heldout"))


def main() -> None:
    tau = json.loads((ROOT / "FREEZE4.json").read_text())["tau"]
    lines = ["# v4 per-class rates at the frozen thresholds", "",
             "Calls with a correct answer, out of all calls on items whose label is yes (sensitivity) or no "
             "(specificity). A failed answer counts as wrong.", "",
             "| Set | Judgment | Judge | Yes items | Sensitivity | Specificity |", "|---|---|---|---|---|---|"]
    for name, items_file, phase in SETS:
        items = {}
        for line in (RESULTS / "raw" / "speed-items" / items_file).read_text().splitlines():
            if line.strip():
                it = json.loads(line)
                items[it["id"]] = it
        calls = [c for c in Ledger(RESULTS / "raw" / phase / "ledger.jsonl").read() if c.get("kind") == "judge-call"]
        for judgment in ("j1", "j2", "j3"):
            yes_items = sum(1 for i in items.values() if i["judgment"] == judgment and i["label"])
            for judge in ("jev", "oai", "llm-none", "llm-med", "rule"):
                if judge == "rule":
                    obs = [(i["label"], bool(i["rule"])) for i in items.values() if i["judgment"] == judgment]
                else:
                    t = tau[judgment][judge]
                    obs = [(items[c["item"]]["label"], c["value"] is not None and c["value"] >= t
                            if c["error"] is None else not items[c["item"]]["label"])
                           for c in calls if c["judge"] == judge and c["judgment"] == judgment]
                pos = [p for lab, p in obs if lab]
                neg = [p for lab, p in obs if not lab]
                lines.append(f"| {name} | {judgment} | {judge} | {yes_items} | {sum(pos)}/{len(pos)} | "
                             f"{sum(not p for p in neg)}/{len(neg)} |")
    text = "\n".join(lines) + "\n"
    out = RESULTS / "analysis" / "v4-narrow-heldout" / "RATES.md"
    out.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
