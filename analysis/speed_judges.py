"""v4 analysis (JUDGE4.md): quality, cost and latency of each judge on each judgment, against fixed rules.

    uv run python analysis/speed_judges.py --mode dev --items <items.jsonl> ... --phase speed-ready-dev ... --out DIR
    uv run python analysis/speed_judges.py --mode heldout --taus FREEZE4.json --items ... --phase ... --out DIR

Each judge call is one observation, since a deployed judgment is one call. A failed answer counts as a wrong
prediction. Every CI is a 95% task-clustered bootstrap. In dev mode, a threshold per judge and judgment is chosen to
maximize balanced accuracy (ties go to the threshold closest to 0.5), together with the reference LLM setting; in
held-out mode those choices are read from the freeze file.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gate.analyze import auroc  # noqa: E402
from gate.common import RESULTS, Ledger  # noqa: E402

JUDGES = ("jev", "oai", "llm-none", "llm-med")
DECISION = ("jev", "oai")
GRID = [round(0.05 * k, 2) for k in range(1, 20)]
MARGIN, BOOT = 0.05, 2000
NAMES = {"ready": "submit-readiness", "j1": "J1 tests ran", "j2": "J2 changed code reached", "j3": "J3 output incomplete"}


def balanced_accuracy(pred: np.ndarray, label: np.ndarray) -> float:
    pos, neg = label == 1, label == 0
    if not pos.any() or not neg.any():
        return float("nan")
    return 0.5 * ((pred[pos] == 1).mean() + (pred[neg] == 0).mean())


def observations(calls: list[dict], items: dict, judge: str, judgment: str) -> list[tuple]:
    """(task, label, probability or None) for every call of a judge on a judgment."""
    return [(items[c["item"]]["task"], int(items[c["item"]]["label"]), c["value"] if c["error"] is None else None)
            for c in calls if c["judge"] == judge and c["judgment"] == judgment and c["item"] in items]


def predict(obs: list[tuple], tau: float) -> tuple[np.ndarray, np.ndarray]:
    label = np.array([o[1] for o in obs])
    pred = np.array([(1 if o[2] >= tau else 0) if o[2] is not None else 1 - o[1] for o in obs])   # failure = wrong
    return pred, label


def choose_tau(obs: list[tuple]) -> float:
    scored = [(balanced_accuracy(*predict(obs, t)), -abs(t - 0.5), t) for t in GRID]
    scored = [s for s in scored if not np.isnan(s[0])]
    return max(scored)[2] if scored else 0.5


def by_task(obs: list[tuple]) -> dict:
    out = defaultdict(list)
    for o in obs:
        out[o[0]].append(o)
    return out


def boot(groups: list[dict], stat, seed: int = 0) -> tuple[float, float]:
    """95% task-clustered bootstrap of stat(*resampled observation lists); groups share the same tasks."""
    tasks = sorted(set().union(*[g.keys() for g in groups]))
    rng, values = np.random.default_rng(seed), []
    for _ in range(BOOT):
        pick = rng.choice(len(tasks), size=len(tasks))
        sample = [[o for i in pick for o in g.get(tasks[i], [])] for g in groups]
        v = stat(*sample)
        if not np.isnan(v):
            values.append(v)
    return (float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))) if values else (np.nan, np.nan)


def pct(values: list[float], q: float) -> float:
    return float(np.percentile(values, q)) if values else float("nan")


def report(item_paths: list[str], phases: list[str], mode: str, taus_path: str | None, out: Path) -> str:
    items = {}
    for path in item_paths:
        for line in Path(path).read_text().splitlines():
            if line.strip():
                it = json.loads(line)
                items[it["id"]] = it
    calls = [c for phase in phases for c in Ledger(RESULTS / "raw" / phase / "ledger.jsonl").read()
             if c.get("kind") == "judge-call"]
    frozen = json.loads(Path(taus_path).read_text()) if taus_path else {}
    choices = {"tau": {}, "reference_llm": {}}
    lines = [f"# v4 {mode}: the same judgment from decision models, an LLM and fixed rules", "",
             f"Phases: {', '.join(phases)}. Calls {len(calls)}. Each call is one observation; a failed answer counts "
             "as wrong. 95% task-clustered bootstrap intervals. Latency excludes calls that needed a retry.", ""]
    for judgment in ("ready", "j1", "j2", "j3"):
        jcalls = [c for c in calls if c["judgment"] == judgment]
        jitems = [i for i in items.values() if i["judgment"] == judgment]
        if not jcalls and not jitems:
            continue
        n_pos = sum(i["label"] for i in jitems)
        lines += [f"## {NAMES[judgment]}: {len(jitems)} items ({n_pos} yes), "
                  f"{len({i['task'] for i in jitems})} tasks", "",
                  "| Judge | Calls | Failed | τ | Balanced accuracy [CI] | AUROC [CI] | Brier | Cost per call | "
                  "Latency median / p95 (s) | Round 1 median | Later rounds median | Cached input |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        obs_of, ba_of = {}, {}
        for judge in JUDGES:
            obs = observations(jcalls, items, judge, judgment)
            if not obs:
                continue
            obs_of[judge] = obs
            tau = frozen.get("tau", {}).get(judgment, {}).get(judge) if mode == "heldout" else choose_tau(obs)
            tau = 0.5 if tau is None else tau
            choices["tau"].setdefault(judgment, {})[judge] = tau
            ba = balanced_accuracy(*predict(obs, tau))
            ba_of[judge] = (ba, tau)
            ci = boot([by_task(obs)], lambda s, t=tau: balanced_accuracy(*predict(s, t)))
            valid = [o for o in obs if o[2] is not None]
            au = auroc([o[2] for o in valid], [bool(o[1]) for o in valid]) if valid else float("nan")
            au_ci = boot([by_task(valid)], lambda s: auroc([o[2] for o in s], [bool(o[1]) for o in s]) if s else np.nan)
            brier = float(np.mean([(o[2] - o[1]) ** 2 for o in valid])) if valid else float("nan")
            jc = [c for c in jcalls if c["judge"] == judge]
            lat = [c["latency"] for c in jc if c["latency"] is not None and c["attempts"] == 1]
            r1 = [c["latency"] for c in jc if c["latency"] is not None and c["attempts"] == 1 and c["round"] == 1]
            later = [c["latency"] for c in jc if c["latency"] is not None and c["attempts"] == 1 and c["round"] > 1]
            inp = sum(c["input_tokens"] for c in jc)
            lines.append(
                f"| {judge} | {len(obs)} | {sum(o[2] is None for o in obs)} | {tau:.2f} | {ba:.3f} [{ci[0]:.3f}, {ci[1]:.3f}] "
                f"| {au:.3f} [{au_ci[0]:.3f}, {au_ci[1]:.3f}] | {brier:.3f} | ${np.mean([c['cost'] for c in jc]):.5f} "
                f"| {pct(lat, 50):.2f} / {pct(lat, 95):.2f} | {pct(r1, 50):.2f} | {pct(later, 50):.2f} "
                f"| {(sum(c['cached_tokens'] for c in jc) / inp if inp else 0):.0%} |")
        if jitems and jitems[0].get("rule") is not None:
            robs = [(i["task"], int(i["label"]), 1.0 if i["rule"] else 0.0) for i in jitems]
            rba = balanced_accuracy(*predict(robs, 0.5))
            rci = boot([by_task(robs)], lambda s: balanced_accuracy(*predict(s, 0.5)))
            ba_of["rule"] = (rba, 0.5)
            obs_of["rule"] = robs
            lines.append(f"| rule | {len(robs)} items | 0 | — | {rba:.3f} [{rci[0]:.3f}, {rci[1]:.3f}] | — | — | $0 | ~0 | — | — | — |")
        # reference LLM and paired differences against it
        llms = [j for j in ("llm-none", "llm-med") if j in ba_of]
        if mode == "heldout":
            ref = frozen.get("reference_llm", {}).get(judgment)
        else:
            ref = max(llms, key=lambda j: (ba_of[j][0], j == "llm-none")) if llms else None
        choices["reference_llm"][judgment] = ref
        if ref:
            lines += ["", f"Reference LLM: `{ref}`. Differences in balanced accuracy against it (margin −{MARGIN}):", ""]
            for other in [j for j in list(DECISION) + ["rule"] + [x for x in llms if x != ref] if j in ba_of]:
                ta, tb = ba_of[other][1], ba_of[ref][1]
                diff = ba_of[other][0] - ba_of[ref][0]
                ci = boot([by_task(obs_of[other]), by_task(obs_of[ref])],
                          lambda a, b, ta=ta, tb=tb: balanced_accuracy(*predict(a, ta)) - balanced_accuracy(*predict(b, tb)))
                verdict = ("no worse (lower bound above the margin)" if ci[0] > -MARGIN else
                           "worse (upper bound below the margin)" if ci[1] < -MARGIN else "not established")
                lines.append(f"- {other} − {ref}: {diff:+.3f} [{ci[0]:+.3f}, {ci[1]:+.3f}]: {verdict}")
        lines.append("")
    text = "\n".join(lines) + "\n"
    out.mkdir(parents=True, exist_ok=True)
    (out / "REPORT.md").write_text(text)
    (out / "choices.json").write_text(json.dumps(choices, indent=1))
    return text


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("dev", "heldout"), required=True)
    parser.add_argument("--items", action="append", required=True)
    parser.add_argument("--phase", action="append", required=True)
    parser.add_argument("--taus")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    print(report(args.items, args.phase, args.mode, args.taus, Path(args.out)))


if __name__ == "__main__":
    main()
