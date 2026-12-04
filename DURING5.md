# v5 protocol: decision models during coding

Written on 2026-12-04, before any v5 run. v1 to v4 results and deliverables are frozen and are not changed by v5.

## Question

v1 to v4 tested decisions at the agent's submission. v5 moves the decision inside the coding loop:
- **The question.** Can a decision model (TypeSafe Jev, OpenAI Decisions) make per-step choices for mini-SWE-agent with
  GPT-5.4 mini so that the agent solves more tasks, or as many tasks faster or more cheaply?
- **The baselines.** It is compared with fixed settings and with explicit rules.
- **The priority.** Adaptive reasoning, choosing the thinking level of each model call.
- **The bar.** The target is a benefit to the whole run (solve rate, runtime, cost), not a faster single judgment.

## Budget

- **Cap.** v5 has its own **$100 API budget**, separate from the v1 to v4 ledger (which stays at $70.42 of $80).
- **What counts.** v5 spend is the sum of `api_cost` over `results/raw/v5-*/ledger.jsonl`. That is the coding model's
  tokens at list price plus every billed decision call.
- **Enforcement.** The runner starts no job once v5 spend passes $95, leaving room for runs already in flight.
- **Not counted.** EC2 time is reported separately.

## Held fixed across arms

- **Agent and limits.** mini-swe-agent 2.4.6 with the upstream `swebench.yaml` prompts and tools. Coding model
  `gpt-5.4-mini-2026-03-17`. 250 steps, $1.00 cost cap, 3600 s wall cap per run. All of this is identical to v1–v4.
- **What an arm changes.** Only the `reasoning_effort` of each model call, or, in the screens below, one in-loop
  decision.
- **Scheduling.** Every arm runs on the same tasks and repeats from a fresh container. All (task, repeat, arm) jobs are
  shuffled into one queue served by a fixed worker pool, so API speed drift affects every arm alike.

## Arms (adaptive reasoning)

| Arm | Thinking level of each model call |
|---|---|
| L | low, always |
| M | medium, always (the v1–v4 agent; reference) |
| H | high, always |
| RS | Rule switch. High on the first call, and after any step whose command failed or ran Python (a test or a reproduction). Low otherwise. |
| JS | Jev switch. Before each call, Jev (Noul) answers the effort question below. High if P(yes) ≥ τ, else low. |
| OS | OpenAI Decisions switch. The same packet and question go to `gpt-6-luna` (predicate). High if P(yes) ≥ τ, else low. |

- **"Failed".** A nonzero exit with some output, a Python traceback, or a test-failure summary. A silent nonzero exit,
  such as `grep` finding nothing, does not count.
- **"Ran Python".** The command runs `python`, `pytest` or a test runner (the v4 command pattern).
- **Effort question.** It is identical for both providers. It asks whether the next action needs careful reasoning
  (understanding the issue, diagnosing an unexpected error or failing test, designing or revising a change, judging
  completeness) or is routine (listing, reading or searching files, running an already planned command).
- **Packet.** Contents:
  - the issue (first 2,000 characters);
  - the number of calls so far, and whether the source has been edited;
  - the agent's latest message (last 600 characters);
  - the last three commands with exit codes;
  - the tail of the latest output (1,500 characters).
- **τ.** 0.5 for both providers, pre-registered. Dev may move a provider to 0.3 or 0.7 only if fewer than 10%, or
  more than 90%, of its dev calls are high.
- **Failures.** A decision call that fails falls back to the rule's choice, and the error is recorded.

## Metrics, per run

- **Solved.** The SWE-bench harness verdict on the final submission, graded in a separate process. A run with no
  submission counts as unsolved.
- **Runtime.** Wall-clock time of the agent loop, from the first call to exit. The breakdown is model time, command
  time and decision time. Container start-up is recorded separately.
- **API cost.**
  - Coding: input, cached and output tokens, reasoning included, at list price.
  - Decisions: every billed decision call.
  - Retried model calls are included where they return usage. Failed attempts return none and are not billed.
- **Also recorded.** The share of high calls, the number of calls, and decision errors.

## Analysis

- **Units.** Tasks are the units. Repeats are averaged within a task.
- **Solve rate.** The paired difference is the mean over tasks. It gets a 95% task-bootstrap interval (10,000
  resamples) and an exact sign-flip p-value.
- **Cost and runtime.** The ratio of task-mean totals between two arms, with a task-bootstrap interval.
- **Quality margin, fixed now.** δ = 0.05 in solve rate. "No worse" is claimed only if the lower 95% bound of
  (arm − reference) is above −0.05. Otherwise equal quality is reported as not established. "Not significantly
  different" is never read as "equal".
- **What counts as an agent benefit on fresh tasks.** A switching arm shows a benefit if either:
  - **(a)** it is no worse than H within δ, and both its cost and runtime ratios against H have upper bounds below 1;
    or
  - **(b)** its solve rate beats L with an interval above 0, at a cost below H's.
- **The decision-model bar.** A decision-model switch adds value over the rule only if it beats RS on one of solve
  rate, cost or runtime without losing on another beyond δ or a 10% ratio.

## Stages

1. **Smoke.** One dev task through every arm. Check that the per-call effort is sent and honored (reasoning tokens
   by effort), that prompt caching survives effort switches, and that cost and timing are recorded.
2. **Dev screen.** dev5 × 1 repeat × 6 arms = 330 runs, estimated $25–30. Tuning happens here only.
3. **Advance rule, fixed now.**
   - L and H always advance as anchors, and RS advances.
   - A decision-model switch advances if, on dev, its solve rate is at least RS's − 0.05, or if its cost and runtime
     are both at least 10% below RS's with a solve rate within 0.05 of RS's.
   - M advances only if the budget allows.
   - Before any fresh run, `FREEZE5.md` records the config hash, arms, τ, primary comparisons and size, and the commit
     is tagged `freeze-v5`.
4. **Fresh held-out.** fresh5 is 40 tasks never selected by any phase, × 2 repeats × the advanced arms.

## Other in-loop decisions: screened offline first

The 110 v1–v4 first-submission trajectories, plus the v5 dev trajectories, measure how often each decision point
arises and how much it could change. A live dev screen follows only if the point occurs in at least 20% of runs and
those runs are disproportionately unsolved; otherwise no decision there has room to help. Rules are used where the
signal is explicit, and a decision model only where it is not.

| Decision | Decision point | Rule (explicit signal) | Candidate intervention |
|---|---|---|---|
| Failure routing | A command fails | Environmental: `command not found`, missing module outside the repository, permission denied, timeout | A short note that the failure comes from the environment, not the code |
| Read more | An output is truncated (over 10,000 characters) | Error lines (traceback, `Error`, `FAILED`) fall in the elided middle | Show those lines; a decision model decides only when there are none |
| Abandon a stalled approach | Steps without progress | The same command run 3 times, or the same failing command 3 times in a row, or 15 steps without a source edit after the first edit | A "step back and reconsider" message, or a fresh restart with the remaining budget |

## Integrity

- **Unchanged from v1–v4.**
  - The agent and decision models never see gold patches, test patches or evaluation tests.
  - Grading is a separate process, and the analysis reads only verdicts.
  - Keys are loaded explicitly and never written to results.
- **Records.** Every run record, trajectory and patch is kept, including failed and capped runs.

## Amendment 1: offline screen results and the read-more design

Written on 2026-12-04, after the offline screen (`analysis/v5_decision_points.py` on the 110 v1–v4 first-submission
runs) and before any read-more run.

| Decision point | Runs with it | Solve rate with / without | Live screen? |
|---|---|---|---|
| Failure matching the environmental rule | 19% | 0.71 / 0.65 | No: under 20%, and those runs were solved more often |
| Any stall signal | 5% | 0.50 / 0.67 | No: under 20% |
| Output over the display limit | 47% | 0.60 / 0.72 | Yes |
| Truncated, with error lines in the hidden middle | 24% | 0.62 / 0.68 | (part of the row above) |

**Read-more screen (dev only).** The gap may only mark harder tasks, so it is tested live:
- **Arms.** Thinking stays at medium in every arm, so each one differs from M only in the read decision.
  - **RX:** append an excerpt of the hidden middle when it contains error lines.
  - **JX / OX:** Jev or OpenAI Decisions answers whether the hidden middle likely holds what the agent needs. Expand if
    P ≥ 0.5. A failed call falls back to RX's choice.
- **Excerpt.** The error lines with two lines of context each, or, with no error lines, the start of the middle. Up to
  4,000 characters.
- **Tasks.** The 38 dev5 tasks where some v1–v4 run had a truncated output (`tasks/dev5-read.txt`).
- **Control.** M is rerun in the same queue (phase `v5-dev-read`).
- **Advance.** A read arm goes to fresh tasks only if, on these tasks, its solve rate is at least 0.05 above M's, or
  it is equal within 0.05 at lower cost.

## Amendment 2: smoke results and a request time cap

Written on 2026-12-04, after the smoke run on `psf__requests-1142` and before the dev screen.

- **Thinking level is honored.** Reasoning tokens averaged about 131 per call at low and 239 at high.
- **Prompt caching survives switching.** In the OpenAI-switch run, 71% of input tokens were cached on low calls and
  48% on high calls.
- **Decision overhead.** About 1 s per run, at 0.06 s (Jev) to 0.11 s (OpenAI) per call.
- **Jev calibration.** Jev's P(yes) on the effort question sat between 0.55 and 0.8 on almost every step (93% high at
  τ = 0.5). The dev screen runs at τ = 0.5 as registered. If Jev is again above 90% high on dev, JS is rerun on dev at
  τ = 0.7, as the protocol allows.
- **Request time cap.** The M smoke run hung on one model request for litellm's full 600 s, then appeared to hang
  again after the retry, so it was stopped and has no record.
  - **Change.** Runtime is a primary metric, so every v5 arm now caps each model request at **180 s** (`timeout`). After
    that, mini's own retry applies.
  - **Recording.** Each call's wall time, retries included, is recorded (`call_seconds`).
  - **Deviation.** This is a change from v1–v4, where the cap was litellm's default. It is the same for every v5 arm.

## Amendment 3: dev screen results and the advance decision

Written on 2026-12-04, after grading the dev screen (`results/analysis/v5-dev/REPORT.md`) and before any read-more
analysis or fresh run. 330 runs (55 dev5 tasks × 1 repeat × 6 arms), all submitted; v5-dev spend $22.97.

| Arm | Solve rate | Mean cost | Mean runtime | Calls | High share |
|---|---|---|---|---|---|
| L | 0.618 | $0.027 | 26 s | 9.1 | 0 |
| M | 0.685 | $0.069 | 64 s | 16.1 | 0 |
| H | 0.685 | $0.093 | 84 s | 18.3 | 1 |
| RS | 0.691 | $0.062 | 51 s | 13.1 | 0.52 |
| JS | 0.691 | $0.100 | 77 s | 16.8 | 0.85 |
| OS | 0.667 | $0.067 | 48 s | 13.2 | 0.38 |

- **Harness timeouts.** Three patches of `sympy__sympy-19040` (from H, M and OS) hit the harness's 1800 s evaluation
  timeout. They are graded once more. If they time out again, they count as unsolved, as SWE-bench counts error
  instances. The table above leaves them out. The advance decision below holds either way.
- **τ stays at 0.5 for both providers.** Of all dev decision calls, Jev chose high on 87% (923 calls) and OpenAI
  Decisions on 47% (724 calls). Both are inside the 10–90% band, so no JS7 or OS rerun is needed.
- **Advance (rule of Stage 3, point estimates).**
  - L, H and RS advance as registered.
  - JS advances: its solve rate equals RS's (0.691).
  - OS advances: 0.667 is within 0.05 of RS's 0.691.
  - M advances only if the budget projection at the freeze allows it.
- **Dev-only observations, not claims.**
  - RS matched H's solve rate at 0.65× H's cost [0.56, 0.75] and 0.53× its runtime [0.44, 0.64]. Its solve-rate
    interval against H, [−0.056, +0.093], does not yet meet the δ = 0.05 "no worse" bar.
  - JS matched RS's solve rate at 1.62× its cost and 1.50× its runtime, because it chose high on most calls.
  - OS cost and ran about the same as RS (ratios 1.04 and 1.03) and solved 0.037 fewer tasks.
  - H was not above M (0.685 each) and cost 1.45× as much. L solved 0.056 fewer than H at 0.29× its cost.
  - Decision overhead: 0.06 s per Jev call and 0.14 s per OpenAI Decisions call, with no errors; decision calls cost
    $0.05 (JS) and $0.07 (OS) over 55 runs.
- **Stall check on v5 trajectories.** A stall signal appeared in at most 9% of the runs of any arm (L 0%, H 9%), so
  the stall screen stays closed. Outputs over the display limit appeared in 33–55% of runs in every arm.

## Amendment 4: read-more results, fresh-run size, and the analysis rules

Written on 2026-12-04, after grading the read-more screen (`results/analysis/v5-dev-read/REPORT.md`) and before any
fresh run. v5 spend so far: $34.87.

**Read-more screen.** 38 tasks × 1 repeat × 4 arms = 152 runs. All runs were submitted and all 133 distinct patches
were graded.

| Arm | Solve rate | Mean cost | Mean runtime | Truncated outputs | Excerpt shown |
|---|---|---|---|---|---|
| M | 0.711 | $0.075 | 64 s | not recorded | none |
| RX (rule) | 0.658 | $0.072 | 63 s | 38 | 12 |
| JX (Jev) | 0.684 | $0.079 | 71 s | 40 | 39 |
| OX (OpenAI Decisions) | 0.684 | $0.083 | 70 s | 42 | 30 |

- **No read arm advances.**
  - RX solved 0.053 fewer tasks than M [−0.158, +0.053], so it is not within 0.05.
  - JX and OX were within 0.05 (−0.026 each) but cost more than M (1.06× and 1.11×). The rule asks for lower cost.
- **What was learned.** Showing the elided middle of long outputs did not help on dev under any policy. Jev said yes
  to almost every read question (39 of 40).

**dev regrade.** H's timed-out `sympy__sympy-19040` patch timed out again and counts as unsolved (H 0.673 on dev).
The M and OS patches are still being regraded. None of this changes a decision.

**Fresh-run size: 80 tasks × 1 repeat instead of 40 × 2.** The cost is the same.
- **Why.** M ran twice on the same 37 dev tasks (in v5-dev and v5-dev-read) and disagreed on only 1 of them. A second
  repeat therefore adds little information, and the intervals are limited by the number of tasks.
- **fresh5b.** 40 more tasks, drawn exactly like fresh5: seed 2683, the same difficulty quota (16, 20, 4), at most 12
  per repository, excluding every earlier selection and fresh5 (`tasks/SELECTION5.md`). Every base commit and image
  matches the grader dataset.
- **Fresh set.** fresh5 + fresh5b = 80 tasks, run in one shuffled queue.

**Fresh arms.**
- L, M, H, RS, JS and OS, with τ = 0.5 for both providers.
- M advances because the budget allows it. The projection, from dev costs by difficulty, is $32, or $41 at 1.3×.

**Analysis rules, fixed now in code (`analysis/v5_effort.py`, tested in `tests/test_v5_effort.py`).**
- **Harness errors.** A patch that errors twice in the harness (for example, the 1800 s evaluation timeout twice)
  counts as unsolved.
- **Criterion (a).** The arm − H solve-rate lower bound is above −0.05, and the cost and runtime ratio upper bounds
  against H are both below 1.
- **Criterion (b).** The arm − L solve-rate lower bound is above 0, and the cost-ratio upper bound against H is below
  1.
- **Decision-model bar (JS, OS vs RS).**
  - *Win:* the solve-rate lower bound is above 0, or a cost or runtime ratio upper bound is below 1.
  - *Loss:* the solve-rate point difference is below −0.05, or a cost or runtime ratio point estimate is above 1.10.
  - An arm passes if it wins and does not lose.
- **Holm.** Sign-flip p-values for solve rate are reported with a Holm adjustment over the 8 primary comparisons:
  RS, JS and OS each against H and L, and JS and OS against RS. The criteria themselves use the unadjusted 95%
  intervals above.
