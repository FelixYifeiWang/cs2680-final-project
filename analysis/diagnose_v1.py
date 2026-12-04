"""Diagnosis of the frozen v1 experiment (read-only; uses the ledgers and verdicts, never harness logs).

    uv run python analysis/diagnose_v1.py            # writes results/analysis/diagnosis-v1/

Breaks the v1 null into components on the held-out set:
  1. choice     - how often D picked a different check than C's rule would have
  2. checks     - whether each check's result carried new evidence about correctness
  3. decisions  - whether the judges moved P(ready) in response to check results
  4. repairs    - whether continues on wrong patches were repaired
and classifies each wrong checkpoint in the C/D arms as ineffective check, poor decision, failed repair, or fixed.
"""

from __future__ import annotations

import csv
import re
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gate.common import Ledger  # noqa: E402

OUT = ROOT / "results/analysis/diagnosis-v1"
ENV_RE = re.compile(r"ModuleNotFoundError|ImportError|ERROR collecting|no tests ran|found no collectors|"
                    r"usage: |error: unrecognized arguments|file or directory not found|SyntaxError: invalid",
                    re.IGNORECASE)
FAIL_RE = re.compile(r"\bFAILED\b|\b\d+ failed\b|^FAIL:|AssertionError|Traceback \(most recent call last\)",
                     re.MULTILINE)


def load(phase: str):
    records = Ledger(ROOT / f"results/raw/{phase}/ledger.jsonl").read()
    verdicts = {(v["instance_id"], v["patch_sha"]): v["resolved"]
                for v in Ledger(ROOT / f"results/eval/{phase}/verdicts.jsonl").read() if v["status"] == "graded"}
    return records, verdicts


def classify_check(check: dict) -> str:
    """pass / code_failure / env_or_broken / timeout, from exit code and output text only."""
    code, out = check.get("exit_code"), check.get("output", "")
    if code == 124:
        return "timeout"
    if code == 0:
        return "pass"
    if check["name"] == "existing_tests" and (code in (4, 5) or (ENV_RE.search(out) and not FAIL_RE.search(out))):
        return "env_or_broken"
    if check["name"] == "repro_rerun" and ENV_RE.search(out) and "Traceback" not in out:
        return "env_or_broken"
    return "code_failure"


OUTCOMES = ("submitted: no check", "submitted: check saw no failure", "submitted despite failing check",
            "returned: repair failed", "returned: fixed")


def wrong_unit_outcomes(records: list[dict], verdicts: dict) -> dict[str, dict[str, int]]:
    """Gate-1 outcome of every configuration on units whose first submission was wrong."""
    prefixes = {r["unit"]: r for r in records if r["kind"] == "prefix"}
    label = {u: verdicts.get((p["task"], p["submission_sha"])) for u, p in prefixes.items()}
    by_class = {r["unit"]: {n: classify_check(c) for n, c in r["checks"].items()}
                for r in records if r["kind"] == "replay"}
    out = {}
    for config in ("R", "B-jev", "B-oai", "C-jev", "C-oai", "D-jev", "D-oai"):
        counts = Counter()
        for r in records:
            if r["kind"] != "branch" or r["config"] != config or label.get(r["unit"]) is not False:
                continue
            e = (r.get("gate_events") or [{}])[0]
            if e.get("accept"):
                if not e.get("check"):
                    counts[OUTCOMES[0]] += 1
                elif by_class.get(r["unit"], {}).get(e["check"]) == "code_failure":
                    counts[OUTCOMES[2]] += 1
                else:
                    counts[OUTCOMES[1]] += 1
            else:
                counts[OUTCOMES[4] if verdicts.get((r["task"], r.get("final_sha"))) else OUTCOMES[3]] += 1
        out[config] = {k: counts[k] for k in OUTCOMES}
    return out


def pct(a, b):
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else f"{a}/0"


def main(phase: str = "heldout") -> None:
    records, verdicts = load(phase)
    prefixes = {r["unit"]: r for r in records if r["kind"] == "prefix"}
    label = {u: verdicts.get((p["task"], p["submission_sha"])) for u, p in prefixes.items()}
    branches = [r for r in records if r["kind"] == "branch"]
    replays = [r for r in records if r["kind"] == "replay"]
    OUT.mkdir(parents=True, exist_ok=True)
    lines = [f"# Diagnosis of the frozen v1 experiment ({phase})", "",
             f"Units: {len(prefixes)}; first-submission (checkpoint) correct: "
             f"{pct(sum(1 for v in label.values() if v), len(label))}.", ""]

    # 1. choice ------------------------------------------------------------------------------------------------
    lines += ["## 1. Did D choose differently from C?", "",
              "| Source | Provider | Multi-option decisions | D differs from C's rule |", "|---|---|---|---|"]
    for prov in ("jev", "oai"):
        ev = [e for r in branches if r["config"] == f"D-{prov}" for e in r.get("gate_events", [])
              if e.get("selected_by") == "model"]
        lines.append(f"| live gates | {prov} | {len(ev)} | {pct(sum(e['check'] != e['rule_would_pick'] for e in ev), len(ev))} |")
    for prov in ("jev", "oai"):
        rows = [(r, Counter(c["choice"] for c in r["providers"][prov]["choice"]).most_common(1)[0][0])
                for r in replays if r["providers"][prov]["choice"]]
        lines.append(f"| replay (modal of 5) | {prov} | {len(rows)} | {pct(sum(m != r['rule'] for r, m in rows), len(rows))} |")
    picks = {prov: Counter(Counter(c["choice"] for c in r["providers"][prov]["choice"]).most_common(1)[0][0]
                           for r in replays if r["providers"][prov]["choice"]) for prov in ("jev", "oai")}
    lines += ["", f"Rule picks: {dict(Counter(r['rule'] for r in replays))}. D picks: jev {dict(picks['jev'])}, "
                  f"oai {dict(picks['oai'])}.", ""]

    # 2. checks -------------------------------------------------------------------------------------------------
    rows = []
    for r in replays:
        for name, check in r["checks"].items():
            rows.append({"unit": r["unit"], "task": r["task"], "check": name, "label": label[r["unit"]],
                         "class": classify_check(check), "exit": check["exit_code"], "seconds": check["seconds"]})
    with (OUT / "checks.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    lines += ["## 2. Did checks produce new evidence about correctness?", "",
              "Every available check ran once on each saved first-submission state (replay). Outcome classes come "
              "from exit codes and output text.", "",
              "| Check | Available | On correct patches: pass / code-failure / env-broken / timeout "
              "| On wrong patches: pass / code-failure / env-broken / timeout |", "|---|---|---|---|"]
    for name in ("existing_tests", "repro_rerun", "patch_static"):
        sub = [x for x in rows if x["check"] == name]
        def dist(flag):
            c = Counter(x["class"] for x in sub if x["label"] is flag)
            return f"{c['pass']} / {c['code_failure']} / {c['env_or_broken']} / {c['timeout']}"
        lines.append(f"| {name} | {len(sub)}/{len(replays)} | {dist(True)} | {dist(False)} |")
    wrong_units = [u for u, v in label.items() if v is False]
    flagged = {u for u in wrong_units for x in rows if x["unit"] == u and x["class"] == "code_failure"}
    false_alarm = {x["unit"] for x in rows if x["label"] is True and x["class"] == "code_failure"}
    lines += ["", f"Wrong first submissions with at least one check reporting a code failure: "
                  f"{pct(len(flagged), len(wrong_units))}. Correct first submissions with one: "
                  f"{pct(len(false_alarm), sum(1 for v in label.values() if v))}.", ""]

    # 3. decisions ----------------------------------------------------------------------------------------------
    lines += ["## 3. Did the judges act on check results?", "",
              "Mean change in P(ready) from adding a check's output to the packet (replay, mean of 5 calls), by "
              "the check's outcome class. A judge that reads the evidence should move up on passes and down on "
              "code failures.", "",
              "| Provider | Check | pass: dP (n) | code failure: dP (n) | env/broken: dP (n) |", "|---|---|---|---|---|"]
    by_class = {r["unit"]: {n: classify_check(c) for n, c in r["checks"].items()} for r in replays}
    for prov in ("jev", "oai"):
        for name in ("existing_tests", "repro_rerun", "patch_static"):
            cells = []
            for cls in ("pass", "code_failure", "env_or_broken"):
                deltas = [st.mean(r["providers"][prov]["ready_with"][name]) - st.mean(r["providers"][prov]["ready_none"])
                          for r in replays if name in r["checks"] and by_class[r["unit"]][name] == cls]
                cells.append(f"{st.mean(deltas):+.2f} ({len(deltas)})" if deltas else "n/a (0)")
            lines.append(f"| {prov} | {name} | " + " | ".join(cells) + " |")
    lines.append("")

    # 4. repairs and 5. classification ----------------------------------------------------------------------------
    lines += ["## 4. Were continues on wrong patches repaired?", "",
              "| Config | Wrong first submissions | Continued on them | Repaired (final correct) | "
              "Continued on correct ones | Broke a correct one |", "|---|---|---|---|---|---|"]
    per_unit_fixed = defaultdict(set)
    for config in ("R", "B-jev", "B-oai", "C-jev", "C-oai", "D-jev", "D-oai"):
        br = [r for r in branches if r["config"] == config]
        wrong = [r for r in br if label[r["unit"]] is False]
        right = [r for r in br if label[r["unit"]] is True]
        cont = lambda r: any(e.get("accept") is False for e in r.get("gate_events", []))
        final = lambda r: verdicts.get((r["task"], r.get("final_sha")))
        fixed = [r for r in wrong if cont(r) and final(r)]
        for r in fixed:
            per_unit_fixed[r["unit"]].add(config)
        lines.append(f"| {config} | {len(wrong)} | {pct(sum(map(cont, wrong)), len(wrong))} | "
                     f"{pct(len(fixed), sum(map(cont, wrong)))} | {pct(sum(map(cont, right)), len(right))} | "
                     f"{sum(1 for r in right if cont(r) and final(r) is False)} |")
    lines += ["", f"Wrong first submissions fixed by at least one configuration: "
                  f"{pct(len(per_unit_fixed), len(wrong_units))}: "
                  + ", ".join(f"{u} ({'/'.join(sorted(c))})" for u, c in sorted(per_unit_fixed.items())), ""]

    lines += ["## 5. Where did the C and D gates lose each wrong first submission?", "",
              "Gate 1 on units whose first submission was wrong. Ineffective check: the chosen check did not report "
              "a code failure and the judge submitted. Poor decision: the check reported a code failure but the "
              "judge submitted. Failed repair: the judge continued but the final patch was still wrong.", "",
              "| Config | Wrong units | Ineffective check | Poor decision | Continued anyway (no failure seen) "
              "| Failed repair | Fixed |", "|---|---|---|---|---|---|---|"]
    for config in ("C-jev", "C-oai", "D-jev", "D-oai"):
        counts = Counter()
        for r in branches:
            if r["config"] != config or label[r["unit"]] is not False or not r.get("gate_events"):
                continue
            e = r["gate_events"][0]
            failure = by_class.get(r["unit"], {}).get(e.get("check")) == "code_failure"
            final = verdicts.get((r["task"], r.get("final_sha")))
            if e.get("accept"):
                counts["poor decision" if failure else "ineffective check"] += 1
            elif final:
                counts["fixed"] += 1
            else:
                counts["failed repair"] += 1
                if not failure:
                    counts["continued without failure"] += 1
        n = sum(counts[k] for k in ("ineffective check", "poor decision", "failed repair", "fixed"))
        lines.append(f"| {config} | {n} | {counts['ineffective check']} | {counts['poor decision']} | "
                     f"{counts['continued without failure']} | {counts['failed repair']} | {counts['fixed']} |")
    lines.append("")
    text = "\n".join(lines) + "\n"
    (OUT / "DIAGNOSIS.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main(*(sys.argv[1:] or []))
