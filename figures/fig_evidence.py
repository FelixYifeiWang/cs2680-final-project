"""Figure: how often each evidence signal fires on wrong versus correct first submissions (graded checkpoints).

v1 signals come from the frozen held-out replay (every v1 check run once on each saved first submission); v2 signals
come from the shared evidence stage of a v2 phase (default: eval2). A useful signal fires on wrong patches and stays
quiet on correct ones. Counts are units (task x repeat); the CSV lists them.
Run: uv run --group figures python figures/fig_evidence.py [v2_phase]  -> figures/fig_evidence.{svg,png,csv}
"""

import csv
import sys

import numpy as np
from style import SCALE, DARK, HATCHES, INK, LIGHT, OUT, ROOT, plt, save

sys.path.insert(0, str(ROOT / "analysis"))
from diagnose_v1 import classify_check  # noqa: E402
from diagnose_v1 import load as load_v1  # noqa: E402

from gate.analyze2 import load as load_v2  # noqa: E402


def rates(units, fires):
    wrong = [u for u in units if u["label"] is False]
    right = [u for u in units if u["label"] is True]
    return (sum(map(fires, wrong)), len(wrong)), (sum(map(fires, right)), len(right))


def main(v2_phase="eval2"):
    rows = []
    records, verdicts = load_v1("heldout")
    pre = {r["unit"]: r for r in records if r["kind"] == "prefix"}
    v1 = [{"label": verdicts.get((r["task"], pre[r["unit"]]["submission_sha"])),
           "classes": {n: classify_check(c) for n, c in r["checks"].items()}} for r in records if r["kind"] == "replay"]
    for name, fires in (("v1: related existing tests fail", lambda u: u["classes"].get("existing_tests") == "code_failure"),
                        ("v1: any v1 check reports a failure", lambda u: "code_failure" in u["classes"].values())):
        (fw, nw), (fr, nr) = rates(v1, fires)
        rows.append({"signal": name, "source": "v1 held-out", "wrong_fires": fw, "wrong_n": nw, "correct_fires": fr, "correct_n": nr})
    records, verdicts = load_v2([v2_phase])
    pre = {r["unit"]: r for r in records if r["kind"] == "prefix"}
    v2 = [{"label": verdicts.get((r["task"], pre[r["unit"]]["submission_sha"])), **r} for r in records
          if r["kind"] == "evidence" and "error" not in r]
    for name, fires in (("v2: critic objects (K)", lambda u: bool(u.get("objection"))),
                        ("v2: verified failing probe (E2)", lambda u: bool(u.get("verified"))),
                        ("v2: existing-test regression", lambda u: bool((u.get("x") or {}).get("regressions")))):
        (fw, nw), (fr, nr) = rates(v2, fires)
        rows.append({"signal": name, "source": f"v2 {v2_phase}", "wrong_fires": fw, "wrong_n": nw, "correct_fires": fr, "correct_n": nr})
    with (OUT / "fig_evidence.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    rows = rows[::-1]
    y = np.arange(len(rows))
    fig, ax = plt.subplots(figsize=(10.5, 4.6))
    w = [r["wrong_fires"] / r["wrong_n"] if r["wrong_n"] else 0 for r in rows]
    c = [r["correct_fires"] / r["correct_n"] if r["correct_n"] else 0 for r in rows]
    ax.barh(y + 0.19, w, height=0.36, color=DARK, edgecolor=INK, hatch=HATCHES[0], label="fires on WRONG first submissions (want high)")
    ax.barh(y - 0.19, c, height=0.36, color=LIGHT, edgecolor=INK, hatch=HATCHES[1], label="fires on CORRECT first submissions (want low)")
    for i, r in enumerate(rows):
        ax.text(w[i] + 0.01, i + 0.19, f"{r['wrong_fires']}/{r['wrong_n']}", va="center", fontsize=10 * SCALE)
        ax.text(c[i] + 0.01, i - 0.19, f"{r['correct_fires']}/{r['correct_n']}", va="center", fontsize=10 * SCALE)
    ax.set_yticks(y, [r["signal"] for r in rows])
    ax.set_xlim(0, 1)
    ax.set_xlabel("Fraction of first submissions on which the signal fires (units: task x repeat)")
    ax.legend(loc="lower right", frameon=True)
    ax.set_title(f"Evidence quality against graded first submissions (v1 held-out replay; v2 {v2_phase})", fontsize=11 * SCALE)
    save(fig, "fig_evidence")


if __name__ == "__main__":
    main(*sys.argv[1:])
