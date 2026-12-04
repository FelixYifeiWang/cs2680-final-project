# v5 results: decision models during coding (freeze v5, 2026-12-04)

v5 is a separate track with its own $100 API budget. The v1 to v4 results, report, poster, demo, blog and public
repository are unchanged.
- **Protocol:** `DURING5.md`, with amendments 1 to 4, written before the data each one governs.
- **Settings:** frozen in `FREEZE5.md` (tag `freeze-v5`) before any fresh-task run.
- **Full tables:** `results/analysis/v5-fresh/REPORT.md` (fresh), `v5-dev` and `v5-dev-read` (screens).

## Bottom line

On 80 fresh SWE-bench Verified tasks, switching GPT-5.4 mini's thinking level per step did not improve
mini-SWE-agent. This held whether a rule, Jev or OpenAI Decisions made the switch.
- **Fixed medium thinking was the best setting.** It solved as many tasks as fixed high thinking (0.738 vs 0.725) at
  0.65× the cost and 0.68× the runtime.
- **No switching arm met a pre-registered benefit criterion.**
  - The rule switch and the OpenAI Decisions switch cost about as much as medium and solved fewer tasks.
  - The Jev switch chose high on 87% of calls, so it cost as much as high thinking with no gain.
- **Neither decision model beat the rule.**
- **The other in-loop decisions also showed no benefit.**
  - Reading more of a truncated output was tested live on dev, and no policy met its bar.
  - Failure routing and stall handling never reached a live test. Their decision points were rare, or the runs that
    hit them were not solved less often.

This repeats the v1 finding at a second decision point. A decision model choosing the action did not beat a simple
fixed policy.

## Design in brief

- **Agent:** mini-swe-agent 2.4.6, upstream `swebench.yaml`, `gpt-5.4-mini-2026-03-17`.
- **Limits:** 250 steps, $1.00 and 3600 s per run, 180 s per model request.
- **What varies:** an arm changes only the `reasoning_effort` of each model call.
- **Arms:**
  - L, M and H: fixed low, medium and high.
  - RS (rule switch): high on the first call and after a failed command or a Python run; low otherwise.
  - JS and OS: Jev or OpenAI Decisions answers, before each call, whether the next step needs careful reasoning.
    High if P(yes) ≥ 0.5.
- **Queue:** all jobs of a phase are shuffled into one queue with 8 workers.
- **Statistics:** tasks are the units, with a 95% task bootstrap and a sign-flip test; quality margin δ = 0.05.

## Fresh tasks (80 tasks × 1 run × 6 arms = 480 runs, all submitted, all graded)

| Arm | Solve rate | Mean cost | Mean runtime | Median runtime | Calls | High-thinking share |
|---|---|---|---|---|---|---|
| L | 0.600 | $0.037 | 41 s | 27 s | 11.9 | 0 |
| **M** | **0.738** | $0.074 | 70 s | 55 s | 16.8 | 0 (medium) |
| H | 0.725 | $0.113 | 102 s | 78 s | 19.7 | 1 |
| RS | 0.662 | $0.074 | 62 s | 44 s | 15.3 | 0.50 |
| JS | 0.688 | $0.124 | 104 s | 63 s | 19.6 | 0.87 |
| OS | 0.637 | $0.071 | 61 s | 41 s | 14.0 | 0.44 |

**Pre-registered criteria.** These are computed by tested code in `analysis/v5_effort.py`.

| Arm | (a) no worse than H, cheaper and faster | (b) better than L, cheaper than H |
|---|---|---|
| RS | not established | not established |
| JS | not established | not established |
| OS | not established | not established |

The decision-model bar (beat the rule switch on one metric, lose on none) was passed by neither JS nor OS.

**Paired comparisons.** a − b; ratios are a / b. Unadjusted 95% intervals, with Holm-adjusted p for the primary
comparisons.

| Comparison | Solve-rate diff [95% CI] | Task wins/losses | Cost ratio | Runtime ratio |
|---|---|---|---|---|
| RS vs H | −0.062 [−0.150, +0.025] | 4/9 | 0.66 [0.56, 0.77] | 0.61 [0.52, 0.72] |
| JS vs H | −0.037 [−0.100, +0.025] | 2/5 | 1.10 [0.94, 1.29] | 1.02 [0.82, 1.29] |
| OS vs H | −0.087 [−0.175, +0.000] | 3/10 | 0.63 [0.54, 0.73] | 0.60 [0.50, 0.70] |
| RS vs L | +0.062 [−0.013, +0.138] | 8/3 | 2.01 [1.75, 2.33] | 1.52 [1.28, 1.77] |
| JS vs L | +0.087 [+0.000, +0.188] | 11/4 | 3.38 [2.81, 4.03] | 2.53 [1.96, 3.25] |
| OS vs L | +0.037 [−0.062, +0.138] | 10/7 | 1.92 [1.64, 2.26] | 1.48 [1.21, 1.82] |
| JS vs RS | +0.025 [−0.050, +0.100] | 6/4 | 1.68 [1.44, 1.94] | 1.67 [1.36, 2.04] |
| OS vs RS | −0.025 [−0.100, +0.050] | 4/6 | 0.96 [0.80, 1.14] | 0.97 [0.81, 1.18] |
| *Secondary* | | | | |
| H vs M | −0.013 [−0.075, +0.050] | 3/4 | 1.53 [1.32, 1.79] | 1.46 [1.26, 1.70] |
| M vs L | +0.138 [+0.037, +0.237] | 14/3 | 2.01 [1.75, 2.33] | 1.70 [1.43, 2.02] |
| H vs L | +0.125 [+0.025, +0.225] | 14/4 | 3.07 [2.55, 3.69] | 2.49 [2.01, 3.05] |
| RS vs M | −0.075 [−0.150, +0.000] | 2/8 | 1.00 [0.86, 1.17] | 0.89 [0.76, 1.04] |
| OS vs M | −0.100 [−0.175, −0.025] | 1/9 | 0.96 [0.84, 1.10] | 0.87 [0.75, 1.02] |

Holm-adjusted p is at least 0.73 for every primary comparison. The OS vs M interval excludes 0, but it is a
secondary, unadjusted comparison.

## What works and what does not

| Idea | Verdict | Evidence |
|---|---|---|
| Fixed medium thinking | **Best cost-quality point tested** | Same solve rate as H on fresh at 0.65× its cost; 0.138 above L |
| Fixed low thinking | Cheapest; loses tasks | 0.125 to 0.138 below M and H on fresh, intervals above 0 |
| Rule switch (low/high) | Does not help | Matched H on dev (0.691) but fell to 0.662 on fresh, at M's cost |
| Jev switch | Does not help | Answered "needs careful reasoning" on 87% of steps, so it behaved like H at H's cost |
| OpenAI Decisions switch | Does not help | 44% high, M-like cost, lowest solve rate of the switches (0.637) |
| Decision-call overhead | Small | About $0.001 per run, and 1.2 s (JS) or 2.3 s (OS) of a 104 s or 61 s run; no decision errors in 2,687 fresh calls |
| Read more of truncated output | Not advanced (dev) | Rule excerpt −0.053 vs M; Jev and OpenAI Decisions excerpts −0.026 each, at 1.06× and 1.11× M's cost |
| Failure routing | Not screened live | Environmental failures in 19% of runs, which were solved *more* often |
| Stall handling | Not screened live | Stall signals in at most 9% of runs in any v5 dev arm, 5% in v1 to v4 |

## Why switching did not pay off (descriptive)

- **Mixing low and high is not the same as medium.**
  - At about medium's cost, RS and OS made about half their calls at low (84 to 126 reasoning tokens per call) and
    half at high (246 to 343). M averaged 254 per call.
  - Both solved 0.075 to 0.100 fewer tasks than M. The losses were on mid-difficulty tasks (15 min to 1 h): M 0.700,
    RS 0.600, OS 0.550.
- **The steps that matter are not obvious from the outside.**
  - The rule's signals (a failure, a Python run) and the decision models' reading of the packet did not pick out the
    steps where extra thinking pays.
  - Jev rated almost every step as needing careful reasoning.
- **Dev screens overstated the rule.**
  - On 55 dev tasks, RS led H by +0.018 and passed the advance rule. On fresh tasks it trailed H by 0.062.
  - With one run per task, arms differ on only a handful of tasks (on fresh, 26 of 80 tasks split the arms). Gaps of
    a few points do not carry over.
- **Unsolved tasks.** 15 of the 80 fresh tasks were unsolved by these runs in every arm, and 39 were solved by every
  arm.

## Dev and fresh side by side

| Arm | Dev solve rate (55 tasks) | Fresh solve rate (80 tasks) | Dev cost | Fresh cost |
|---|---|---|---|---|
| L | 0.618 | 0.600 | $0.027 | $0.037 |
| M | 0.673 | 0.738 | $0.069 | $0.074 |
| H | 0.673 | 0.725 | $0.093 | $0.113 |
| RS | 0.691 | 0.662 | $0.062 | $0.074 |
| JS | 0.691 | 0.688 | $0.100 | $0.124 |
| OS | 0.655 | 0.637 | $0.067 | $0.071 |

On dev, three `sympy__sympy-19040` patches (H, M, OS) timed out in the harness twice and count as unsolved. On
fresh, every patch was graded.

## Spend and compute

| Phase | Runs | API cost |
|---|---|---|
| Smoke | 5 | $0.16 |
| Dev screen | 330 | $22.97 |
| Read-more screen | 152 | $11.75 |
| Fresh | 480 | $39.37 |
| **Total v5** | **967** | **$74.24 of $100** |

API cost includes every coding-model call at list price and every billed decision call. The v1 to v4 ledger is
unchanged at $70.42. EC2 (one m7i.4xlarge) ran about 5.5 hours since its last start, billed separately.

## Limits

- **Setup.** One coding model, one scaffold and one benchmark.
- **Switch design.** The switches chose only between low and high, at one pre-registered threshold. A medium/high
  switch, or tuned thresholds, were not tested.
- **Sample.** 80 fresh tasks with one run each. Solve-rate intervals are about ±0.06 to ±0.10 wide on each side, so
  an effect of a few points in either direction cannot be ruled out.
- **Request cap.** All v5 arms used a 180 s request cap, a deviation from v1 to v4 that is the same in every arm.

## Recommendation for the frozen deliverables

The evidence is in. These are recommendations only; no deliverable has been changed.
- **Report or blog.** An optional short section, "Extension: decisions during coding", with the fresh table and the
  bottom line above. It strengthens the main message: decision models did not beat simple fixed policies at either
  decision point. The v1 to v4 claims need no change.
- **Poster.** Optional, at most one line, for example: "Follow-up on 80 fresh tasks: switching thinking level per
  step (rule, Jev or OpenAI Decisions) did not beat fixed medium thinking." If space is tight, leave it out.
- **Public repository.** If v5 is mentioned, add the v5 code and results with this file.

## Reproduce

```bash
for p in v5-smoke v5-dev v5-dev-read v5-fresh; do tar -xzf results/archive/traj-$p.tar.gz -C results/raw/$p; done
uv run python analysis/v5_effort.py --phase v5-fresh --out results/analysis/v5-fresh
uv run python analysis/v5_effort.py --phase v5-dev --out results/analysis/v5-dev
uv run python analysis/v5_effort.py --phase v5-dev-read --out results/analysis/v5-dev-read --pairs RX:M,JX:M,OX:M,JX:RX,OX:RX
uv run pytest -q tests/test_during.py tests/test_v5_effort.py tests/test_tasks5.py
```

The run itself is `python -m gate.during batch ...` as given in `FREEZE5.json`. It needs Docker, the SWE-bench
images and both provider keys. Grading is `python -m gate.evaluate --phase <phase>`.
