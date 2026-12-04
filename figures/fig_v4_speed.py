"""Figure: v4, the same judgment from decision models, gpt-5.4-mini and a rule. Measured per-call latency against
quality: (a) J1 "did this command run a test?" on held-out at the frozen thresholds; (b) submit-readiness on dev.
The CSV also carries the estimated seconds a judge would add per run (occasions per run x median latency), which is
an estimate, not a measured end-to-end effect.

Sources: results/raw/speed-narrow-heldout, results/raw/speed-ready-dev (+ speed-items, FREEZE4.json), saved runs.
Run: uv run --group figures python figures/fig_v4_speed.py -> figures/fig_v4_speed.{svg,png,csv}
"""

import csv
import json

import numpy as np
from style import ACCENT, DARK, INK, MID, OUT, ROOT, SCALE, plt, save

from analysis.speed_e2e import per_run
from analysis.speed_judges import balanced_accuracy, boot, by_task, observations, predict
from gate.analyze import auroc
from gate.common import RESULTS, Ledger

JUDGES = [("jev", "Jev"), ("oai", "OpenAI Decisions"), ("llm-none", "gpt-5.4-mini, no reasoning"),
          ("llm-med", "gpt-5.4-mini, medium reasoning")]
MARK = {"jev": ("o", MID), "oai": ("s", MID), "llm-none": ("^", DARK), "llm-med": ("D", DARK)}


def load(items_file, phase):
    items = {}
    for line in (RESULTS / "raw" / "speed-items" / items_file).read_text().splitlines():
        if line.strip():
            it = json.loads(line)
            items[it["id"]] = it
    calls = [c for c in Ledger(RESULTS / "raw" / phase / "ledger.jsonl").read() if c.get("kind") == "judge-call"]
    return items, calls


def latency(calls, judge, judgment):
    lat = [c["latency"] for c in calls if c["judge"] == judge and c["judgment"] == judgment
           and c["latency"] is not None and c["attempts"] == 1]
    return float(np.median(lat)), float(np.percentile(lat, 95))


def main():
    tau = json.loads((ROOT / "FREEZE4.json").read_text())["tau"]["j1"]
    j1_items, j1_calls = load("narrow-heldout.jsonl", "speed-narrow-heldout")
    r_items, r_calls = load("ready-dev.jsonl", "speed-ready-dev")
    runs = per_run()
    py_per_run = float(np.mean([r["python_cmds"] for r in runs]))
    active = float(np.median([r["active_s"] for r in runs]))
    table = []
    for judge, name in JUDGES:
        obs = observations(j1_calls, j1_items, judge, "j1")
        ba = balanced_accuracy(*predict(obs, tau[judge]))
        lo, hi = boot([by_task(obs)], lambda s, t=tau[judge]: balanced_accuracy(*predict(s, t)))
        med, p95 = latency(j1_calls, judge, "j1")
        cost = float(np.mean([c["cost"] for c in j1_calls if c["judge"] == judge and c["judgment"] == "j1"]))
        robs = [o for o in observations(r_calls, r_items, judge, "ready") if o[2] is not None]
        r_auc = auroc([o[2] for o in robs], [bool(o[1]) for o in robs])
        r_med, r_p95 = latency(r_calls, judge, "ready")
        r_cost = float(np.mean([c["cost"] for c in r_calls if c["judge"] == judge]))
        table.append({"judge": judge, "name": name, "j1_balanced_accuracy": ba, "j1_ci_low": lo, "j1_ci_high": hi,
                      "j1_latency_median_s": med, "j1_latency_p95_s": p95, "j1_cost_per_call": cost,
                      "ready_auroc_dev": r_auc, "ready_latency_median_s": r_med, "ready_latency_p95_s": r_p95,
                      "ready_cost_per_call": r_cost, "est_ready_s_per_run": r_med,
                      "est_j1_every_command_s_per_run": py_per_run * med,
                      "median_agent_active_s": active, "python_commands_per_run": py_per_run})
    rule = [i for i in j1_items.values() if i["judgment"] == "j1"]
    rule_ba = balanced_accuracy(*predict([(i["task"], int(i["label"]), 1.0 if i["rule"] else 0.0) for i in rule], 0.5))
    table.append({"judge": "rule", "name": "rule (no call)", "j1_balanced_accuracy": rule_ba, "j1_latency_median_s": 0.0})
    with (OUT / "fig_v4_speed.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)

    fig, (a, b) = plt.subplots(1, 2, figsize=(11.5, 4.6))
    for r in table[:-1]:
        marker, color = MARK[r["judge"]]
        a.errorbar(r["j1_latency_median_s"], r["j1_balanced_accuracy"],
                   yerr=[[r["j1_balanced_accuracy"] - r["j1_ci_low"]], [r["j1_ci_high"] - r["j1_balanced_accuracy"]]],
                   fmt=marker, ms=9 * SCALE, color=color, mec=INK, ecolor=INK, capsize=3, label=r["name"])
        b.plot(r["ready_latency_median_s"], r["ready_auroc_dev"], marker, ms=9 * SCALE, color=color, mec=INK)
    a.plot(0.02, rule_ba, "X", ms=10 * SCALE, color=ACCENT, mec=INK, label="rule (no call; plotted at 0.02 s)")
    for ax in (a, b):
        ax.set_xscale("log")
        ax.set_xlabel("Measured median s per call (log)")
    a.set_xlim(0.012, 2.5)
    a.set_ylim(0.85, 1.01)
    a.set_ylabel("Balanced accuracy (95% task CI)")
    a.set_title("(a) J1 \"did this command run a test?\"\nheld-out, 232 commands, frozen thresholds")
    b.axhline(0.75, color=ACCENT, ls="--", lw=1.2)
    b.text(0.045, 0.765, "pre-registered bar (0.75)", color=ACCENT, fontsize=9 * SCALE)
    b.set_xlim(0.03, 30)
    b.set_ylim(0.45, 0.85)
    b.set_ylabel("AUROC")
    b.set_title("(b) submit-readiness\ndev, 30 saved submissions")
    a.legend(loc="lower right", fontsize=8.5 * SCALE, framealpha=0.95)
    fig.tight_layout()
    save(fig, "fig_v4_speed")


if __name__ == "__main__":
    main()
