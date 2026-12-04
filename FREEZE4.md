# Freeze v4 (before any held-out v4 call)

Frozen 2026-12-03 ~22:36 UTC (time corrected from the file's timestamp; the held-out judging began at 22:38 UTC), after the dev screens and before any held-out item was built or judged. The protocol is
`JUDGE4.md`, with amendment 1. The machine-readable choices are in `FREEZE4.json`.

## Choices from dev

- **Readiness: no held-out evaluation.** The pre-registered rule required dev AUROC ≥ 0.75 and balanced accuracy ≥
  0.70 for some judge. The best dev AUROC was 0.691 (gpt-5.4-mini at medium reasoning), with OpenAI Decisions at
  0.685 (`results/analysis/v4-ready-dev/REPORT.md`). Readiness is reported from dev and from v1's existing
  held-out replay.
- **Narrow judgments J1–J3** go to held-out with these thresholds τ, each chosen to maximize dev balanced accuracy:

| Judgment | Jev | OpenAI Decisions | gpt-5.4-mini none | gpt-5.4-mini medium | Reference LLM |
|---|---|---|---|---|---|
| J1 tests ran | 0.60 | 0.60 | 0.50 | 0.90 | medium |
| J2 changed code reached | 0.25 | 0.60 | 0.80 | 0.50 | medium |
| J3 output incomplete | 0.65 | 0.95 | 0.50 | 0.80 | medium |

- **Held-out run.**
  - **Tasks.** v1 `heldout` and `eval2`, at most 3 commands per run, with the same selection, re-execution, tracer
    and labels as dev.
  - **Judges.** All four. The primary comparisons are the decision models and the rules against the reference LLM,
    with the δ = 0.05 margin.
  - **Calls.** 2 rounds at concurrency 4, from the EC2 host with nothing else running.

## Frozen files (SHA-256, first 16 hex digits)

| File | Hash |
|---|---|
| `gate/speed.py` | `06c6729f553f7dd1` |
| `gate/tracer/gate_trace_boot.py` | `f956a17b9ed8ce38` |
| `analysis/speed_judges.py` | `168cd4086a40e2f8` |
| `JUDGE4.md` | `9986c10ee56cc627` |
| `FREEZE4.json` | `1241835d6289c8af` |
| `results/raw/speed-items/narrow-dev.jsonl` | `f51ec20b8a0f6479` |
| `results/raw/speed-items/ready-dev.jsonl` | `e0ae12bdeb5e4c0b` |

## Disclosure

Shortly before 22:29 UTC, before this freeze, I started a held-out re-execution by mistake. I stopped it within
minutes. Its partial output file was deleted without being read, and its log was overwritten by the real run. Nothing
from it reached any judge, analysis or choice. The held-out items were then built afresh after this freeze (finished
22:38 UTC).

## Caveats known at freeze time

- **Thresholds were chosen in-sample.** The dev balanced accuracies are optimistic.
- **Positives are rare on dev.** J1 has 9 positive items in 4 tasks, J2 has 3 in 3 tasks, J3 has 3 in 2 tasks. The
  held-out intervals will be the real test.
- **The J3 rule is near-certain by construction.** The template prints a truncation or timeout notice whenever an
  output is incomplete.
