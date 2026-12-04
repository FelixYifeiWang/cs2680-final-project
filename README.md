# Judge, check, or send it back?

**What helps a coding agent when it says it is done.** Felix Wang, CS2680 (Harvard), final project, December 2026.

When [mini-SWE-agent](https://github.com/SWE-agent/mini-swe-agent) with GPT-5.4 mini submits a patch for a
[SWE-bench Verified](https://www.swebench.com/) issue, a harness can accept it, have a decision model judge the
evidence, run one more check first, or send the work back. This repository compares those choices from identical saved
agent states, using two decision APIs (TypeSafe Jev and OpenAI Decisions).

**Main results** (details and uncertainty in [REPORT.md](REPORT.md)):
- **The one replicated gain.** Sending the work back once was the one gain that replicated: +0.075 resolve rate on
  each of two held-out sets of 20 tasks. Pooled, post hoc: +0.075, 95% CI [+0.025, +0.150]. It cost about 2.2× as
  much.
- **Judging.** Judging the evidence, with or without a rule-picked or model-picked check, gave no reliable
  improvement.
- **Why.** Checks rarely exposed a wrong patch, and returned patches were rarely fixed.
- **Speed.** Decision models answered a narrow judgment 4 to 12 times faster per call than GPT-5.4 mini, measured.
  - Equal quality was not established at a pre-set margin.
  - No run got faster, because this agent makes no such calls.
- **During coding (v5, a follow-up with its own budget; [RESULTS5.md](RESULTS5.md)).** On 80 held-out tasks, the
  thinking-level switches tested (a rule, Jev or OpenAI Decisions choosing low or high thinking before each model
  call) did not beat fixed medium thinking. Fixed medium solved 0.738 at $0.074 and 70 s per run; fixed high solved
  0.725 at $0.113 and 102 s.

## Contents

| Path | What it is |
|---|---|
| [REPORT.md](REPORT.md) | The results report: every experiment, number, interval and limitation |
| [RESULTS.md](RESULTS.md) | v1 details |
| [RESULTS5.md](RESULTS5.md) | v5 details: decisions during coding |
| [FREEZE.md](FREEZE.md), [FREEZE2.md](FREEZE2.md), [SCREEN3.md](SCREEN3.md), [JUDGE4.md](JUDGE4.md), [FREEZE4.md](FREEZE4.md), [DURING5.md](DURING5.md), [FREEZE5.md](FREEZE5.md) | Protocols, rules and choices, each written before its runs |
| `gate/` | The experiment code: agent pause and resume, checks, judges, critic, runners, grading, statistics |
| `analysis/` | Analysis scripts that turn raw ledgers into the reported tables |
| `figures/` | One script per figure, with its SVG, PNG and the CSV of plotted values |
| `results/raw/<phase>/` | Raw measurements: run ledgers, saved agent states, every patch, critic probes. Agent trajectories are in `results/archive/*.tar.gz` |
| `results/eval/<phase>/` | Grading verdicts (pass or fail per patch) and SWE-bench harness reports |
| `results/analysis/` | Generated analysis reports |
| `tasks/` | Task splits, fixed by seed before any run |
| `tests/` | Unit tests (no API calls) |
| `poster/` | The 36 × 24 in poster (`poster.pdf`), its builder, and print notes |
| `demo/` | Two-minute animated walkthrough of both decision points and their results (`walkthrough.html`), and its video |
| `configs/`, `tools/` | Model price registry for the agent; remote-run helper |

## Path 1: reproduce every result from the saved data (no API keys, no Docker, no cost)

Requirements:
- **Python environment.** [uv](https://docs.astral.sh/uv/), which installs Python 3.12 and the exact package
  versions in `uv.lock`.
- **Platform.** macOS or Linux.
- **Poster PDF only:** Google Chrome.
- **Video only:** Node 22 or newer, Chrome and ffmpeg.

```bash
git clone <this repository> && cd <repository folder>
uv sync
uv run pytest -q                    # unit tests, no API calls
```

Then unpack the agent trajectories and rebuild every analysis, figure and the poster from `results/`:

```bash
for a in results/archive/traj-*.tar.gz; do p=$(basename "$a" .tar.gz); tar -xzf "$a" -C "results/raw/${p#traj-}"; done
uv run python -m gate.analyze --phase heldout --out results/analysis/heldout
uv run python -m gate.analyze2 --phase eval2 --set eval2 --out results/analysis/eval2
uv run python analysis/diagnose_v1.py
uv run python analysis/selection_headroom.py
uv run python analysis/independent_attempts.py
uv run python analysis/strong_review.py
uv run python analysis/speed_judges.py --mode dev --items results/raw/speed-items/ready-dev.jsonl --phase speed-ready-dev --out results/analysis/v4-ready-dev
uv run python analysis/speed_judges.py --mode dev --items results/raw/speed-items/narrow-dev.jsonl --phase speed-narrow-dev --out results/analysis/v4-narrow-dev
uv run python analysis/speed_judges.py --mode heldout --taus FREEZE4.json --items results/raw/speed-items/narrow-heldout.jsonl --phase speed-narrow-heldout --out results/analysis/v4-narrow-heldout
uv run python analysis/speed_rates.py
uv run python analysis/speed_e2e.py
uv run python analysis/v5_effort.py --phase v5-dev --out results/analysis/v5-dev
uv run python analysis/v5_effort.py --phase v5-dev-read --out results/analysis/v5-dev-read --pairs RX:M,JX:M,OX:M,JX:RX,OX:RX
uv run python analysis/v5_effort.py --phase v5-fresh --out results/analysis/v5-fresh
uv run python analysis/v5_decision_points.py                      # v5 offline screen; prints its table
bash figures/build_all.sh
uv run --group figures python poster/build_poster.py && bash poster/render.sh     # needs Chrome
node demo/export_video.mjs                                        # optional: re-export the walkthrough video
```

**Checking the outputs.** Every generated file should match the committed version byte for byte, so `git status`
shows no changes.
- **Exceptions.** `poster/poster.pdf` and `poster/poster-preview.png` embed a render date. The video depends on the
  local Chrome and ffmpeg.
- **Not regenerated.** `results/analysis/dev2/REPORT.md` is kept as originally generated, before a later correction
  of critic cost accounting (see REPORT.md, "Spend"), so it is not in the list above.

## Path 2: rerun the experiments (paid API calls)

These commands call the OpenAI and TypeSafe APIs and cost real money. The amounts actually spent are below. Model
outputs are sampled, so a rerun is a replication: it should not be expected to match the saved results exactly.

Requirements:
- **Host.** An x86_64 Linux host with Docker and about 300 GB of free disk, for the SWE-bench images.
- **Keys.** A dotenv file containing `OPENAI_API_KEY` and `TYPESAFE_API_KEY`, with its path in `GATE_KEY_FILE`. Only
  those two names are read, and keys never enter a container.
- **Budget limits.** Runners stop starting jobs once the v1 to v4 phases together reach $80 (`gate.run2.GLOBAL_CAP`).
  v5 has its own limit: no job starts once the v5 phases reach $95 (`gate.during.CAP`). Each command also has its own
  `--cap`.

```bash
export GATE_KEY_FILE=/path/to/keys.env
uv run python -m gate.run api-check            # one tiny call per provider, under $0.01
```

| Experiment | Protocol | Commands | API spend in this study |
|---|---|---|---|
| v1: decision-model judges and checks | `FREEZE.md` | below | $21.95 |
| v2: critic, verified failures, restarts | `FREEZE2.md` | below | $33.17 (dev2 $13.38, smoke $0.72, eval2 $19.07) |
| v3: stronger reviewer or coder (screen) | `SCREEN3.md` | below | $12.09 |
| v4: decision models versus an LLM | `JUDGE4.md`, `FREEZE4.md` | below | $3.21 |
| v5: decisions during coding (separate $100 budget) | `DURING5.md`, `FREEZE5.md` | below | $74.24 (smoke $0.16, dev $22.97, read-more $11.75, held-out $39.37) |

```bash
# v1 (20 held-out tasks x 2 repeats; prefixes, 8 branches each, replay, grading, analysis)
uv run python -m gate.run pull --set heldout
uv run python -m gate.run batch --set heldout --repeats 2 --phase heldout --workers 6 --replay --cap 40
uv run python -m gate.evaluate --phase heldout --workers 12

# v2 (dev2 screen, then the frozen fresh evaluation set)
uv run python -m gate.run pull --set eval2
uv run python -m gate.run2 batch --set dev2 --repeats 2 --phase dev2 --workers 6 --cap 25
uv run python -m gate.run2 batch --set eval2 --repeats 2 --phase eval2 --configs R,K,K0,RK,E2,R2,FR --workers 6 --cap 30
uv run python -m gate.evaluate --phase eval2 --workers 12

# v3 (stronger reviewer on dev2's saved states; stronger coder)
uv run python -m gate.run2 batch --set dev2 --repeats 2 --phase dev2-sr --source-phase dev2 --critic-model gpt-5.4-2026-03-05 --configs KS,RKS --cap 7 --workers 5
uv run python -m gate.run2 batch --set dev2 --repeats 2 --phase dev2-sc --coder-model gpt-5.4-2026-03-05 --configs A --cap 9 --workers 5
uv run python -m gate.evaluate --phase dev2-sr --workers 8 && uv run python -m gate.evaluate --phase dev2-sc --workers 8

# v4 (readiness on dev; narrow judgments labelled by traced re-execution; timed judging)
uv run python -m gate.speed items-ready --phase dev --phase dev2 --out results/raw/speed-items/ready-dev.jsonl
uv run python -m gate.speed judge --items results/raw/speed-items/ready-dev.jsonl --phase speed-ready-dev --rounds 3 --concurrency 4 --cap 1.5
uv run python -m gate.speed reexec --phase heldout --phase eval2 --per-run 3 --out results/raw/speed-items/reexec-heldout.jsonl
uv run python -m gate.speed items-narrow --reexec results/raw/speed-items/reexec-heldout.jsonl --out results/raw/speed-items/narrow-heldout.jsonl
uv run python -m gate.speed judge --items results/raw/speed-items/narrow-heldout.jsonl --phase speed-narrow-heldout --rounds 2 --concurrency 4 --cap 3

# v5 (whole runs; each arm sets the thinking level of every model call; dev screens, then the frozen held-out run)
uv run python -m gate.run pull --set fresh5 && uv run python -m gate.run pull --set fresh5b
uv run python -m gate.during batch --set dev5 --phase v5-dev --arms L,M,H,RS,JS,OS --workers 8
uv run python -m gate.during batch --set dev5 --phase v5-dev-read --arms M,RX,JX,OX --tasks $(cat tasks/dev5-read.txt) --workers 8
uv run python -m gate.during batch --set fresh5,fresh5b --phase v5-fresh --arms L,M,H,RS,JS,OS --repeats 1 --workers 8
for p in v5-dev v5-dev-read v5-fresh; do uv run python -m gate.evaluate --phase $p --workers 12; done
```

Then run the Path 1 analysis commands on the new ledgers. `tools/ec2.sh` is the helper used here to sync, run and
fetch over ssh. Its host alias and key file location are set by environment variables.

## Hardware, software and models

| | Used for | Details |
|---|---|---|
| Run host | All agent runs, checks, critic, grading, re-execution, judge timing | AWS EC2 m7i.4xlarge (16 vCPU, 64 GB RAM, 300 GB gp3), us-east-1, Ubuntu 24.04, Docker 29.1.3 |
| Analysis machine | Analyses, figures, poster, video | macOS 26.5 on Apple Silicon (arm64), Chrome 158, ffmpeg 9.0, Node 24 |
| Python | Everything | 3.12 via uv; pinned in `uv.lock`: mini-swe-agent 2.4.6, swebench 5.0.2, litellm 1.112.1, httpx 0.29.0, numpy 2.5.5, matplotlib 3.10.9, datasets 5.2.0 |
| Coding model | The agent (every version); all repairs | `gpt-5.4-mini-2026-03-17`, `reasoning_effort: medium` (v5 arms set it per call), upstream `swebench.yaml` prompts and tools, 250 steps, $1.00 and 3600 s per run; v5 also caps each model request at 180 s |
| Decision models | Judges and check choosers | TypeSafe `jev-1.14.0`; OpenAI Decisions `gpt-6-luna` (an alias with no dated snapshot; the served model is logged on every call) |
| Stronger model | v3 reviewer or coder | `gpt-5.4-2026-03-05` |
| Prices | Every cost figure | `gate/common.py` (`PRICES`), read from the providers' pricing pages on 2026-12-02 and 2026-12-03 |

## Workload: tasks and splits

All tasks come from SWE-bench Verified (`princeton-nlp/SWE-bench_Verified`, test split). They were chosen by seed
before any run, using only instance id, repository and difficulty. Gold patches and tests never reach any policy.

| Split | Size | Used for | File |
|---|---|---|---|
| dev | 5 tasks | v1 development | `tasks/dev.json` |
| heldout | 20 tasks × 2 repeats | v1 frozen evaluation; v4 held-out commands | `tasks/heldout.json` |
| reserve | 10 tasks | replacements, if an image failed (none was needed) | `tasks/reserve.json` |
| dev2 | 10 tasks × 2 repeats | v2 and v3 screens; v4 development states | `tasks/dev2.json` |
| eval2 | 20 tasks × 2 repeats | v2 frozen fresh evaluation; v4 held-out commands | `tasks/eval2.json` |
| dev5 | 55 tasks × 1 run | v5 screens: the dev, heldout, dev2 and eval2 tasks (the read-more screen used the 38 in `tasks/dev5-read.txt`) | `tasks/dev5.json` |
| fresh5 + fresh5b | 80 tasks × 1 run | v5 frozen held-out evaluation; tasks no earlier phase selected | `tasks/fresh5.json`, `tasks/fresh5b.json` |

- **Seeds and quotas.** Seeds are 2680 (v1), 2681 (v2), and 2682 and 2683 (v5's fresh5 and fresh5b). The quotas and
  repository caps are in `tasks/SELECTION.md`, `tasks/SELECTION2.md` and `tasks/SELECTION5.md`.
- **Statistics.** Tasks are the units of analysis: repeats are averaged within a task, and every interval is a 95%
  paired task bootstrap.

## Where each reported number comes from

| Result | Raw measurements | Generated by | Figure |
|---|---|---|---|
| v1 resolve rates, costs and contrasts (A, R, B, C, D) | `results/raw/heldout/ledger.jsonl`, `results/eval/heldout/verdicts.jsonl` | `gate/analyze.py` → `results/analysis/heldout/` | `figures/fig_v1_results.*` |
| v1 diagnosis (evidence, decision, repair) | the same | `analysis/diagnose_v1.py` → `results/analysis/diagnosis-v1/` | `figures/fig_v1_diagnosis.*` |
| v2 fresh evaluation (A, R, R2, K, K0, RK, E2, FR) | `results/raw/eval2/`, `results/eval/eval2/` | `gate/analyze2.py` → `results/analysis/eval2/` | `figures/fig_v2_results.*`, `figures/fig_evidence.*` |
| Replication of sending back once (per set and pooled) | heldout, dev2 and eval2 ledgers and verdicts | `figures/fig_r_replication.py` | `figures/fig_r_replication.*` |
| dev2 screen | `results/raw/dev2/`, `results/eval/dev2/` | `results/analysis/dev2/REPORT.md` | — |
| Patch selection and best-of-2 headroom | dev, dev2 (held-out descriptive) | `analysis/selection_headroom.py`, `analysis/independent_attempts.py` | — |
| v3 stronger reviewer or coder | `results/raw/dev2-sr/`, `results/raw/dev2-sc/` and their verdicts | `analysis/strong_review.py` → `results/analysis/v3-screen/` | — |
| v4 readiness (dev) | `results/raw/speed-ready-dev*/`, `results/raw/speed-items/ready-dev.jsonl` | `analysis/speed_judges.py` → `results/analysis/v4-ready-dev/` | `figures/fig_v4_speed.*` (b) |
| v4 narrow judgments (held-out) | `results/raw/speed-items/reexec-heldout.jsonl`, `narrow-heldout.jsonl`, `results/raw/speed-narrow-heldout/` | `analysis/speed_judges.py`, `analysis/speed_rates.py` → `results/analysis/v4-narrow-heldout/` | `figures/fig_v4_speed.*` (a) |
| v4 per-run estimate | saved agent states of 110 runs; v4 call ledgers | `analysis/speed_e2e.py` → `results/analysis/v4-e2e/` | poster |
| v5 dev screens (thinking level; reading more) | `results/raw/v5-dev/`, `results/raw/v5-dev-read/` and their verdicts | `analysis/v5_effort.py` → `results/analysis/v5-dev/`, `v5-dev-read/` | — |
| v5 offline screen (failure routing, stalls, long outputs) | saved first-submission states of the 110 v1 to v4 runs (v5 trajectories when their phases are named) | `analysis/v5_decision_points.py` | — |
| v5 held-out (L, M, H, RS, JS, OS) | `results/raw/v5-fresh/ledger.jsonl`, `results/eval/v5-fresh/verdicts.jsonl` | `analysis/v5_effort.py` → `results/analysis/v5-fresh/` | — |
| API spend | every `results/raw/*/ledger.jsonl` | `gate.run2.total_spend` (v1 to v4); `gate.during.v5_spent` (v5) | — |
| v5 figure values (per arm: held-out solve rate, cost, runtime; dev solve rate; paired difference from fixed medium) | v5-fresh and v5-dev ledgers and verdicts | `figures/fig_v5_effort.py` | `figures/fig_v5_effort.*` |
| Poster visuals | `figures/fig_v1_results.csv`, `fig_v2_results.csv`, `fig_r_replication.csv`, `fig_v5_effort.csv` | `poster/build_poster.py` | `poster/poster.pdf` |

Every figure labels its axes and units and uses marker shapes, not only color, so it stays legible in grayscale.

## Integrity

- **What policies see.** Agents, judges, the critic and checks see only the issue text and what the agent produced.
  Task files hold no gold or test fields, and the loader refuses any that do.
- **Code check.** A unit test fails if the run path uses evaluator-only information.
- **Clean starts.** Every container is checked at startup for git history beyond the base commit.
- **Throwaway clones.** Checks and the critic run in throwaway clones, and the agent's container is checked to be
  unchanged afterwards.
- **Freezes.** Settings were frozen before each evaluation set ran.
  - Tags and commit hashes in the freeze records refer to the original development repository.
  - This repository holds the final code, which regenerates every analysis from the saved data.
- **Keys.** Only the two provider keys are loaded, never into containers. Results were scanned for key values before
  they left the run host and before publication.
- **Harness test logs.** SWE-bench harness test logs are not included. Only pass or fail verdicts and harness
  reports are.

## Demo and poster

- **Walkthrough.** `demo/walkthrough.html` is a two-minute (115 s) animated walkthrough: both decision points, the v5
  router variants (fixed, rule, Jev or OpenAI Decisions), the submission versions, and the measured results of each.
  - It runs offline in a browser: Space plays or pauses, the arrow keys move between scenes, and the chips pick a
    version.
  - The architecture scenes are diagrams, not recordings of a run. The two results scenes show measured values from
    the figure CSVs.
  - `demo/walkthrough.mp4` is the same animation exported frame by frame (`node demo/export_video.mjs`).
- **Poster.** `poster/poster.pdf` is the 36 × 24 in print poster: one coding agent with two decision points (during
  coding and at submission), then the key result of each. Print settings and font sizes are in `poster/PRINT.md`;
  earlier versions are in `poster/backup-*/`.

## Credits and AI use

- **Reproduced prompts.** The reject-once message and the independent critic prompt are reproduced verbatim from
  Zhang et al., "Rethinking Verification in Agent Harnesses", arXiv:2610.34577 (CC BY 4.0). The attribution is in
  `gate/decide.py` and `gate/review.py`.
- **Task data.** It comes from SWE-bench Verified.
- **License.** Code and data in this repository are released under the MIT License (see `LICENSE`). The reproduced
  prompt text keeps its CC BY 4.0 terms.
- **AI use.** I defined the research direction, guided experiment choices, reviewed and challenged the findings, and
  directed their presentation. Claude Code assisted with literature research, implementation, and experiments.
