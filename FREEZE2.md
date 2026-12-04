# Freeze v2 (before any eval2 run)

Frozen 2026-12-03 ~06:12 UTC (time corrected from the file's timestamp; eval2 began seconds later, at 06:12:42 UTC), after screening on dev2, before any eval2 task ran. The v1 experiment, its freeze
(`FREEZE.md`) and its raw results are unchanged. v1's exact code is tagged `freeze-v1-results`.

## Why these arms (from the diagnosis and the dev2 screen)

**Diagnosis of v1** (`results/analysis/diagnosis-v1/DIAGNOSIS.md`):
- **Evidence was the main failure.** v1's checks flagged only 2 of the 14 wrong first submissions, and they flagged
  6 of the 26 correct ones.
- **Repair was the second.** Returns to the agent fixed 0-29% of wrong patches.
- **Decisions mattered least.** Jev's P(ready) did move with test results.

**dev2 screen** (10 tasks × 2 repeats, `results/analysis/dev2/REPORT.md`):
- **Critic evidence was more selective.** The reproduced critic objected to 4/10 wrong and 1/10 correct first
  submissions. v1's checks had flagged 2/14 wrong and 6/26 correct.
- **Repairs still rarely succeeded.** The critic's returns fixed 1 of 5 and broke 1 correct patch.
- **Rare triggers:**
  - Verified probes flagged 2/10 wrong and 0/10 correct first submissions, and their repairs fixed none.
  - Existing-test regressions (X) flagged 2/10 wrong and 1/10 correct.
  - The fresh attempt on verified failures (F) fired only 2/20 times.
- **Resolve rates:**

| Config | Resolve rate |
|---|---|
| A | 0.50 |
| R | 0.60 |
| R2 | 0.60 |
| FR | 0.60 |
| RK | 0.55 |
| K0 | 0.55 |
| K, E2, X, F | 0.50 |

- **X and F are dropped.** Their evidence was poor and they rarely fired.
- **R2 and K0 stay as mechanism ablations.**

## Arms on eval2 (20 fresh tasks × 2 repeats; shared prefix; one shared evidence stage per unit)

| Config | At the first submission |
|---|---|
| A | Accept: unmodified mini-SWE-agent 2.4.6. |
| R | Reject once with the published message (arXiv:2610.34577, design 9). |
| R2 | Reject twice, then accept. Dose ablation of R. |
| K | Reproduced independent critic (arXiv:2610.34577, design 15, task-first with changes). It returns its feedback when it objects. |
| K0 | K's objection triggers R's generic message instead. Feedback-content ablation. |
| RK | Every first submission returns once: K's feedback when the critic objects, otherwise R's message. |
| E2 | Only failing critic probes verified on clean clones go back. No judge. |
| FR | Fresh restart under R's trigger and the same remaining budget, carrying the previous patch and the rejection. |

Settings are as in v1: GPT-5.4 mini `gpt-5.4-mini-2026-03-17` at medium reasoning, 250 steps, $1.00, 3600 s.
- **The critic** is the same model and runs in a throwaway clone. Its caps are 40 steps, $0.40 and 1200 s.
- **Probes** are classified as `code_failure` only for an explicit assertion or test failure, or a repository crash
  absent on the base code. Setup, configuration and missing-module errors count as `env`.

## Pre-registered analysis (`gate/analyze2.py`)

- **Primary contrasts** (resolve rate; tasks are the units, repeats averaged; exact sign-flip test; task bootstrap;
  Holm across 3):
  - K − A
  - RK − R
  - FR − R
- **Secondary, estimates only:**
  - R − A and R2 − R
  - K − K0 and K − R
  - RK − A, FR − A, E2 − A and E2 − R
  - Cost and time for every arm
- **Evidence quality:** critic objection and verified-probe rates on wrong versus correct first submissions.
- **Boundary condition:** difficulty, '<15 min fix' versus harder.

**Hypotheses** (from dev2; a null result is acceptable):
- **H1:** K ≈ A. Better detection, but repairs rarely succeed.
- **H2:** RK ≤ R. Information does not add to a blind second chance.
- **H3:** FR ≈ R.

## Code hash

SHA-256 over `gate/*.py`, `configs/model_registry.json`, `tasks/*.json`, `pyproject.toml` and `uv.lock`, computed as
in FREEZE.md:

`23e03c0f69789eb262f7209e93b49125739239055c16c71feab41169f4b78674`

## Spend limits

- **Code-enforced caps:** $80 of API across every phase (`gate.run2.GLOBAL_CAP`), and a $30 cap for the eval2
  phase.
- **At freeze:** $35.82 spent across all phases.
