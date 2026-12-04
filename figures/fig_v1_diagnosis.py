"""Figure: where the frozen v1 gates lost the 14 wrong first submissions (held-out, 40 units).

For each configuration, the gate-1 outcome on units whose first submission failed grading: submitted without a
check, submitted although the chosen check saw no failure (ineffective evidence), submitted despite a failing check
(poor decision), returned to the agent but still wrong (failed repair), returned and fixed.
Source: results/raw/heldout + results/eval/heldout via analysis/diagnose_v1.wrong_unit_outcomes.
Run: uv run --group figures python figures/fig_v1_diagnosis.py -> figures/fig_v1_diagnosis.{svg,png,csv}
"""

import csv
import sys

import numpy as np
from style import SCALE, DARK, HATCHES, INK, LIGHT, MID, OUT, PALE, ROOT, plt, save

sys.path.insert(0, str(ROOT / "analysis"))
from diagnose_v1 import OUTCOMES, load, wrong_unit_outcomes  # noqa: E402

COLORS = [PALE, LIGHT, "#f2c9b8", MID, DARK]


def main():
    records, verdicts = load("heldout")
    data = wrong_unit_outcomes(records, verdicts)
    with (OUT / "fig_v1_diagnosis.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["config", *OUTCOMES])
        for c, counts in data.items():
            writer.writerow([c, *[counts[k] for k in OUTCOMES]])
    assert sum(data["R"].values()) == 14 and data["R"]["returned: fixed"] == 3, "numbers differ from DIAGNOSIS.md"
    configs = list(data)[::-1]
    fig, ax = plt.subplots(figsize=(10.5, 4.4))
    left = np.zeros(len(configs))
    for k, (outcome, color, hatch) in enumerate(zip(OUTCOMES, COLORS, HATCHES)):
        vals = np.array([data[c][outcome] for c in configs])
        ax.barh(configs, vals, left=left, color=color, hatch=hatch, edgecolor=INK, lw=0.8, label=outcome)
        for i, v in enumerate(vals):
            if v:
                ax.text(left[i] + v / 2, i, str(v), ha="center", va="center", fontsize=11 * SCALE, color=INK,
                        bbox=dict(facecolor="white", edgecolor="none", pad=1.5, alpha=0.9))
        left += vals
    ax.set_xlabel("Wrong first submissions (units out of 14)")
    ax.set_xlim(0, 14)
    ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.45, -0.18), frameon=False)
    ax.set_title("Frozen v1: why judged gates rarely fixed a wrong patch (held-out, 14 of 40 units wrong at first submission)",
                 fontsize=11 * SCALE)
    save(fig, "fig_v1_diagnosis")


if __name__ == "__main__":
    main()
