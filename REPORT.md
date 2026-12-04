# Judge, check, or ask again? What helps a coding agent at its own submission

Felix Wang, CS2680 final project (research track), December 2026. This is the concise report. Details are in
[RESULTS.md](RESULTS.md) (v1), [FREEZE.md](FREEZE.md), [FREEZE2.md](FREEZE2.md), [SCREEN3.md](SCREEN3.md),
[JUDGE4.md](JUDGE4.md), [FREEZE4.md](FREEZE4.md), [DURING5.md](DURING5.md) and [FREEZE5.md](FREEZE5.md) (protocols),
[RESULTS5.md](RESULTS5.md) (v5), `results/analysis/*/REPORT.md` (all contrasts), and
[DIAGNOSIS.md](results/analysis/diagnosis-v1/DIAGNOSIS.md).

**In short.**
- **The one replicated gain.** A blind second chance (reject once, R) beat the unmodified agent on every task set.
- **Readiness gating.** Gating on a submit-readiness judgment did not reliably improve resolution, whether the
  judgment came from decision models, model-chosen checks or a reproduced critic.
- **Bottleneck.** The headroom is in evidence and repair.
- **Speed study.** On narrow operational judgments, decision models were faster and cheaper per call than
  GPT-5.4 mini. Quality non-inferiority and end-to-end benefit were not established.
- **During coding (v5, a follow-up with its own budget).** On 80 held-out tasks, the thinking-level switches we
  tested (a rule, Jev or OpenAI Decisions choosing low or high thinking per step) did not beat fixed medium thinking.
  Fixed medium solved as many tasks as fixed high (0.738 vs 0.725) at 0.65× the cost.

## Question and claim

When a coding agent says it is done, a harness can do one of these:
- accept the submission;
- have a model judge the evidence the agent already shows;
- run one more check first;
- send the work back.

We ask which of these actually raises correctness per dollar, and why. We tested this on mini-SWE-agent 2.4.6 with
GPT-5.4 mini, on SWE-bench Verified.

**Claim, falsifiable and tested on fresh tasks.** For this agent, gains at the submission point are limited by two
things:
1. Whether any evidence exposes a wrong patch.
2. Whether the agent can repair it when told.

Judging the decision better barely matters. The fresh, frozen eval2 set supported this:
- **Judging.** Dedicated decision models judging existing evidence, or one extra rule-chosen or model-chosen check,
  did not beat the unmodified agent.
- **The critic.** The reproduced published critic gave +0.025, and its selectivity on development tasks did not
  replicate.
- **Informed returns.** Adding information to the return (RK) or restarting fresh (FR) did not beat a blind second
  chance.
- **The one consistent gain** was a blind second chance (R): +0.075 on each held-out set, with no harm, at about 2.2×
  the cost. No individual test is significant.

**Later screens and a side question** (dev screens unless stated):
- **No better selection.** Selecting between patches had no headroom over R.
- **Stronger model.** A stronger GPT-5.4 reviewer or coder only tied R.
- **Speed, v4 held-out.** Decision models answered narrow judgments 4–12× faster than GPT-5.4 mini, but equal
  quality was not established, and this agent makes no such calls.
- **During coding, v5 held-out (80 tasks).** Switching the coding model's thinking level per step did not beat fixed
  medium thinking, whether a rule, Jev or OpenAI Decisions made the switch. Dev screens of three other in-loop
  decisions found nothing to take to held-out.

## Closest work and the gap

| Work | What it does | How we relate to it |
|---|---|---|
| Rethinking Verification in Agent Harnesses (arXiv:2610.34577) | Submit-time gates and independent critics. Live runs, about 29 SWE tasks, no confidence intervals. | We reproduce two of its designs at our decision point: reject-once (R) and the task-first critic (K). |
| ECLoop (arXiv:2607.28815) | Rule-checked evidence conditions gate edits and submission in mini-swe-agent with GPT-5-mini. | It never judges the patch and never runs a check. No official code. |
| Done, But Still Working (arXiv:2611.22901) | Early-stop rules and a fresh judge, mostly replayed, with open models. | Our task-as-unit statistics follow it. |
| JevCoder (arXiv:2610.19596) | Jev guides repair and auto-submits after a passing check. | It never selects checks. |
| Fast Models, Slow Evidence (Li, arXiv:2610.02267) | A paired, self-audited evaluation of System-1 decision models in LLM agent harnesses; cited in the proposal. | v4 asks a related question (decision models versus an LLM for the same judgment) in our harness; we did not reproduce its setup. |

**What is new here.**
- The decision point (the agent's own submission) is held fixed, and so is the judge, while only the evidence
  varies: none, a rule-chosen check, or a model-chosen check.
- A cross-provider replication with two decision APIs.
- A component diagnosis on identical saved states: evidence versus decision versus repair.
- On a fresh preselected set, a controlled comparison of an active critic, verified-failure repair, fresh restart,
  and the published reject-once gate, with ablations.

## Design and controls

**Shared prefix.** Each (task, repeat) runs the unmodified agent to its first submission. The messages, counters,
budget and container are then saved. Every configuration resumes from that identical state.
- Fork fidelity was verified on every branch: an identical file manifest and an identical next request.
- Checks and the critic run in throwaway clones holding exactly the submitted patch.

**Grading.** The SWE-bench harness grades every final patch and every checkpoint in a separate process. No policy
sees reference patches or hidden tests.

**Task sets.** All were fixed by seed before any run. The v1 to v4 sets are disjoint; v5's dev set reuses them, and its
held-out set is new:

| Set | Size | Role |
|---|---|---|
| v1 dev | 5 | Development |
| v1 held-out | 20 | Main v1 evaluation |
| v1 reserve | 10 | Replacements |
| v2 dev2 | 10 | Screening |
| v2 eval2 | 20 | Fresh evaluation |
| v5 dev5 | 55 | v5 screening: the v1 dev, v1 held-out, dev2 and eval2 tasks |
| v5 fresh5 + fresh5b | 80 | v5 held-out evaluation: tasks no earlier phase selected |

**Freezes.** Protocols and code hashes were frozen before each evaluation set ran.

**Statistics.**
- Tasks are the units; repeats are averaged within a task.
- Primary contrasts use an exact paired sign-flip test with Holm correction.
- Intervals are 95% task-level bootstraps.
- No power claim is made. With 20 tasks, only large effects are detectable.

**Spend** is enforced in code, at $80 of API across the v1 to v4 phases. v5 had a separate $100 budget, with the
runner stopping at $95.

## v1: judging with decision APIs (frozen; 20 held-out tasks × 2 repeats)

![v1 results](figures/fig_v1_results.svg)

- **No judged configuration (B, C, D) beat the unmodified agent (A = 0.650).** The model-chosen check (D) did not beat the
  rule (C):

| Provider | D − C resolve rate | 95% CI | Sign-flip p |
|---|---|---|---|
| Jev | +0.025 | [0.000, 0.075] | 1.0 |
| OpenAI Decisions | −0.025 | [−0.075, 0.000] | 1.0 |

- **The published reject-once gate resolved most:** R = 0.725, +0.075 over A, CI [0.000, 0.150], at +$0.083 per
  run.

## One level deeper: why v1 did not help

![v1 diagnosis](figures/fig_v1_diagnosis.svg)

1. **Evidence.** v1's checks flagged only 2 of the 14 wrong first submissions, and they flagged 6 of the 26
   correct ones.
   - Existing tests passed on 11 of the 14 wrong patches.
   - The agent's own repro passed on all 14.
2. **Decisions.** Jev did move P(ready): −0.26 on a failing test and +0.14 on a pass. OpenAI Decisions rose on
   passes but ignored failures. Decisions were a minor loss.
3. **Repair.** When a gate returned a wrong patch, the agent fixed it 0-29% of the time. Most returns carried no
   actionable failure. Only 3 of 14 wrong units were fixed by any configuration.

## v2 screening on dev2 (10 tasks × 2 repeats; used for choices, not for claims)

![evidence quality](figures/fig_evidence.svg)

**Evidence quality improved, repair did not.**
- The reproduced critic (K) objected to 4/10 wrong and 1/10 correct first submissions, far more selective than
  v1's checks. Its returns fixed 1 of 5 and broke 1 correct patch through scope creep.
- Verified failing probes were precise but rare, firing on 2/10 wrong and 0/10 correct first submissions.
  - Most critic probes failed for setup or environment reasons: 28 of 44.
  - The critic prints observations rather than asserting them, so there is little to verify.
- Existing-test regressions were also rare, firing on 2/10 wrong and 1/10 correct.

| Config | Resolve rate |
|---|---|
| A | 0.50 |
| R | 0.60 |
| R2 | 0.60 |
| FR | 0.60 |
| RK | 0.55 |
| K0 | 0.55 |
| K, E2, X, F | 0.50 |

**Dropped:** X and F, for poor evidence and rare triggering. The remaining arms were frozen for eval2.

## v2 on the fresh evaluation set (eval2; 20 tasks × 2 repeats; frozen before running)

![v2 results](figures/fig_v2_results.svg)

The run produced 320 runs and 156 distinct graded patches, with no grading or branch errors. Full contrasts are in
`results/analysis/eval2/REPORT.md`.

| Config | Resolve rate | Policy cost $/run | Policy time s/run | Returned | Helpful / harmful returns |
|---|---|---|---|---|---|
| A unmodified | 0.675 | 0.062 | 41 | 0/40 | — |
| R reject once (published) | **0.750** | 0.140 | 95 | 40/40 | 3 / 0 |
| R2 reject twice | 0.700 | 0.205 | 139 | 40/40 | 3 / 2 |
| K published critic + feedback | 0.700 | 0.117 | 104 | 5/40 | 1 / 0 |
| K0 critic objection, generic message | 0.675 | 0.117 | 104 | 5/40 | 0 / 0 |
| RK reject once, critic feedback if it objects | 0.675 | 0.180 | 163 | 40/40 | 2 / 2 |
| E2 verified failures only | 0.675 | 0.128 | 113 | 5/40 | 0 / 0 |
| FR fresh restart, previous patch as fact | 0.675 | 0.117 | 94 | 40/40 | 0 / 0 |

**Pre-registered primary contrasts** (Holm across 3): none is significant.

| Contrast | Resolve rate difference | 95% CI | Sign-flip p |
|---|---|---|---|
| K − A | +0.025 | [0.000, 0.075] | 1.0 |
| RK − R | −0.075 | [−0.150, 0.000] | 0.25 |
| FR − R | −0.075 | [−0.200, 0.000] | 0.5 |

**Evidence quality did not replicate on fresh tasks.** On dev2 the critic had looked selective, objecting to 4/10
wrong and 1/10 correct first submissions. On eval2 it objected to 1/13 wrong and 4/27 correct ones.
- **The critic's objections on correct patches were scope creep.** It asked for stricter behaviour than the issue
  required: colons in URL passwords, uint64 edge cases, field-name aliases.
- **"Verified" failing probes fired only on correct patches (5/27).** Some probes fail on purpose: one pytest probe
  asserts 0 to inspect report formatting. Others failed on Django test-setup errors. A failing model-written probe is
  not a counterexample unless its intended outcome is known.

**Boundary condition (pre-registered: difficulty).**
- On the 8 '<15 min' tasks, every policy resolved 0.875, so there was no headroom.
- On the 12 harder tasks:

| Config | Resolve rate on harder tasks |
|---|---|
| A, K0, RK, E2, FR | 0.542 |
| R2 | 0.583 |
| K | 0.583 |
| R | 0.667 |

On eval2, gains came only from harder tasks. On v1 held-out they did not: two of R's three improved tasks there were '<15 min' tasks.

## What helps, what does not, and why

![R replication](figures/fig_r_replication.svg)

### What helps: a blind second chance (R)

R gained over A on every task set:

| Task set | R − A |
|---|---|
| v1 held-out | +0.075 |
| dev2 | +0.10 |
| eval2 | +0.075 |

- **Pooled over the two held-out sets (post hoc, 40 tasks):** +0.075, CI [+0.025, +0.150], sign-flip p = 0.06.
  Five tasks improved and none got worse.
- **Cost:** about 2.2× the unmodified agent, roughly +$0.08 and +54 s per run.
- **Reproduction:** this reproduces the direction and size of the published "Reject completion" result (+5.3 pp in
  arXiv:2610.34577) in a different harness and model.

### What does not help

1. **Judging with dedicated decision APIs** (v1 B/C/D, Jev or OpenAI Decisions). The decision model chose checks no
   better than a rule.
2. **The reproduced published critic** (K, +0.025). Its findings are often real defects, but on fresh tasks it
   objected more often to correct patches than to wrong ones.
3. **Adding the critic's feedback to R** (RK, −0.075 vs R). Two correct patches were broken chasing scope creep.
4. **More rejection** (R2, −0.05 vs R). Two over-revisions broke correct patches.
5. **Verified-failure repair without a judge** (E2, ±0). It never fired on a wrong patch.
6. **A fresh restart instead of continuing** (FR, −0.075 vs R). It fixed nothing.

### Why

- **Evidence.** The headroom at this decision point is in evidence and repair, not in the decision. Existing checks
  almost never see a wrong patch.
- **Model-written probes.** An LLM critic's probes produce plausible but unreliable requirements. The v2 critic was
  the same model as the agent. A stronger critic (gpt-5.4, screened in v3) flagged more wrong patches without
  breaking correct ones, but the original coder's repairs still did not get past R.
- **What R does.** The agent re-examines its own work, in its own context, without being pushed toward an external
  and possibly wrong requirement. That helped a few tasks and never hurt here.
- **Restarts.** A fresh restart discards the context that makes that re-examination useful.
- **Acting on noisy feedback.** Over-revision is the observed cost: RK and R2 broke 2 correct patches each.

## A direction screened out: choosing the final patch instead of deciding whether to continue

**Idea.** A decision model, Jev or OpenAI Decisions, could pick between the first patch and the revised one, rather
than decide whether to continue. That could keep R's fixes and undo its harms.

**Prior work** on choosing among candidate patches is established: Agentless reranking, CodeMonkeys' selector,
SWE-Gym and R2E-Gym verifiers, and the OpenHands critic's best-of-k. It is motivated by evidence that self-revision
can make answers worse. So the only possible contribution here would have been two-candidate selection with decision
APIs, and only if it paid off.

**Headroom.** Measured first, on the development runs only (`analysis/selection_headroom.py`,
`results/analysis/selection-headroom/HEADROOM.md`):
- **v1 dev, 10 units.** Every first patch was correct.
- **dev2, 20 units, R as the reviser.** No unit had a correct first patch and a wrong revision, and 2 had the
  reverse. The oracle choosing between them equals always-revised, 0.600, with 0.000 headroom. R2, RK and FR also
  show 0.000; only K shows +0.050, from a single unit each way.
- **All candidates.** Even an oracle over the first patch and every revised candidate reaches 0.650. That is 5
  points above always-revised, at roughly eight times the patch-generation cost.

**Decision.** By the rule set in advance, there was too little headroom, so this direction stopped there: no new runs
and no spend. **This means always-revised (R) is already at the oracle for this choice.**

**Held-out sets** (description only; they did not inform the decision):
- The pattern holds: under R, no correct first patch was ever made wrong, in v1 held-out or in eval2.
- Selection headroom appears only for the arms that broke patches, R2 and RK on eval2, at +0.050 each.
- Always-R (0.750) already matches or beats those arms' oracles.

## A second direction screened out: selecting between independent attempts

**Idea.** Generate two independent attempts and let Jev or OpenAI Decisions pick one. This is best-of-n with a
selector, an established accuracy technique (CodeMonkeys, SWE-Gym and R2E-Gym verifiers, the OpenHands critic's
best-of-k). It is not a contribution of this project.

**Measured first, without new generation**, on the existing repeated runs (`analysis/independent_attempts.py`,
`results/analysis/independent-attempts/COMPLEMENTARITY.md`). Each task's two repeats are independent first
submissions.
- **v1 dev, 5 tasks:** both attempts always succeeded, so there is no headroom.
- **dev2, 10 tasks:** one attempt gives 0.500 and the best-of-2 oracle 0.600, from 2 discordant tasks. The
  single-agent continuation baseline at the same budget, R, also scores 0.600, at $0.174 per task against $0.171 for
  two attempts.
- **The two discordant tasks are exactly the ones R already fixes**, in both repeats.

**Decision.** A perfect selector would at best tie R, and a real one can only do worse. Per the stated rule, the
direction stopped there: no selectors built, no runs, no spend.

**Held-out sets** (description only):

| Set | Best-of-2 oracle | R |
|---|---|---|
| v1 held-out | 0.750 | 0.725 |
| eval2 | 0.700 | 0.750 |

Across all sets, independent attempts disagreed on 7 tasks. R solved 12 of the 14 repeat slots on those tasks.

**Interpretation.** The run-to-run variance that best-of-n exploits sits on the same near-miss tasks that a second
look in context also fixes. For this agent, continuing captures it more cheaply than sampling and selecting.

## A third direction screened out: a stronger reviewer versus a stronger coder

**Question.** Is a stronger model worth more as a reviewer guiding the original coder, or as the coder itself? Does
either beat R once every review, tool and repair cost is counted?

**Setup.** Written down before any run in `SCREEN3.md`, with its go/no-go rule.
- **Stronger model.** `gpt-5.4-2026-03-05`: the same family and generation as the coder, at 3.33× its price.
- **Arms.**
  - KS: K's protocol with gpt-5.4 as the critic.
  - RKS: RK's protocol with gpt-5.4 as the critic.
  - AS: gpt-5.4 as the coder in the unmodified agent.
- **Reviewer protocol fixed.** The same verbatim critic prompt, tools, 40-step limit, verdict format, feedback
  template and return path. Only the model changes, and its cost cap is scaled to the same token budget.
- **States.** KS and RKS reviewed the same 20 paused dev2 first submissions as v2's K and RK, and gpt-5.4-mini did
  every repair.
- **Rule.** Advance an arm to a fresh frozen evaluation only if its dev2 resolve rate is at least R + 0.10, it breaks
  at most one correct first submission, and the remaining budget covers the evaluation.

**dev2 screen** (10 tasks × 2 repeats; a development set, not a held-out result; `analysis/strong_review.py`,
`results/analysis/v3-screen/SCREEN.md`):

| Arm | Resolve rate | Policy cost $/run | Policy time s/run |
|---|---|---|---|
| A, gpt-5.4-mini | 0.500 | 0.086 | 57 |
| R, reject once | 0.600 | 0.174 | 120 |
| R2, reject twice | 0.600 | 0.287 | 205 |
| K, mini critic | 0.500 | 0.174 | 160 |
| RK, mini critic | 0.550 | 0.209 | 185 |
| **KS**, gpt-5.4 critic | 0.600 | 0.293 | 204 |
| **RKS**, gpt-5.4 critic | 0.600 | 0.356 | 232 |
| **AS**, gpt-5.4 as coder | 0.600 | 0.264 | 144 |

**Reviewer capability matters inside the fixed protocol.** On the same 20 paused first submissions:

| Critic | Objects on wrong ones | Objects on correct ones | Correct patches broken by the return | Cost per review |
|---|---|---|---|---|
| gpt-5.4-mini | 4/10 | 1/10 | 1 | $0.058 |
| gpt-5.4 | 6/10 | 2/10 | 0 | $0.165 |

KS − K was +0.100 (95% CI [0.000, 0.300]), from one task, sympy-12489.
- **Extra catch.** gpt-5.4 flagged its wrong first submission, which the mini critic missed, and the repair fixed it.
- **No harm on the correct repeat.** On the correct repeat, the mini critic's objection had led the coder to break a
  correct patch. gpt-5.4's objection did not.

**But no arm beat R.**
- **Same tasks, higher cost.** KS, RKS and AS each scored 0.600 and solved exactly the tasks R solves. Each cost
  more: $0.26–0.36 per run against R's $0.17.
- **At the same budget.** At about R2's budget, KS ($0.293) and AS ($0.264) tied R2 ($0.287) as well.
- **Flagged but not repaired.** On pylint-8898 and astropy-13398, the gpt-5.4 critic objected in all four runs, and
  none of gpt-5.4-mini's repairs became correct. Repair by gpt-5.4 after review was not tested.
- **Never flagged.** Neither critic flagged django-11790 or matplotlib-23299.
- **Unsolved in every v3 run.** astropy-13398, django-11790 and matplotlib-23299 were unsolved in every run of
  every arm, including gpt-5.4 as the coder. pylint-8898 was solved once, by R2. That is what these runs show. They
  do not establish whether any of these models could solve them.

**Decision.** No arm reached the threshold of 0.700, so v3 stopped at the screen and no fresh evaluation ran. API
spend for v3 was $12.09 (smoke $0.58, reviewer arms $6.24, coder arm $5.27). As in v2, a dev2 screen of 10 tasks
can only show large effects. A tie with R here does not rule out a smaller gain.

## v4: the same judgment from a decision model, an LLM or a rule

**Question.** Can Jev or OpenAI Decisions make the same concise judgment as gpt-5.4-mini, faster or more cheaply,
without losing quality? Plans, margin and splits were written before any call in `JUDGE4.md`, and choices were frozen
in `FREEZE4.md` before held-out.
- **Fixed inputs.** Every judge gets identical evidence text and question wording, and answers once without tools.
- **Labels.** They come from execution, never from a model: the SWE-bench verdict for readiness, and a traced
  re-run of the agent's own commands for the narrow judgments.
- **Quality margin.** δ = 0.05 balanced accuracy. A decision model counts as "no worse" only if the lower end of
  its 95% task-clustered interval against the reference LLM is above −0.05.
- **Timing protocol.**
  - Calls go from the EC2 host at concurrency 4 for every judge, in randomized judge and item order.
  - There are 3 rounds on dev and 2 on held-out.
  - Cached tokens are recorded, and round 1 is reported apart from later rounds.
  - **Correction to the plan.** `JUDGE4.md` says the readiness packets had gone to the decision models on
    2026-12-02. In fact v1's dev packets went to them about 20 hours earlier, on 2026-12-03 at 02:23–02:30 UTC, and
    dev2's never had. Round-1 and later-round latencies were the same.

**Instrument amendment** (before any narrow judging call). An audit of the labeller against visible run evidence
found four faults:
- the command filter matched file paths;
- a command's own `PYTHONPATH` disabled the tracer;
- temporary test files were missed, and helpers counted as tests;
- import-time definitions counted as "changed code".

All four were fixed and documented (`JUDGE4.md`, amendment 1).

**Readiness is unreliable for every judge** (dev, 30 paused first submissions, 3 rounds;
`results/analysis/v4-ready-dev/REPORT.md`):

| Judge | AUROC [95% CI] | Median / p95 latency | Cost per call |
|---|---|---|---|
| Jev | 0.614 [0.326, 0.856] | 0.06 / 0.08 s | $0.00008 |
| OpenAI Decisions | 0.685 [0.360, 0.952] | 0.14 / 0.30 s | $0.00009 |
| gpt-5.4-mini, no reasoning | 0.651 [0.333, 0.901] | 0.59 / 0.88 s | $0.00085 |
| gpt-5.4-mini, medium reasoning | 0.691 [0.378, 0.961] | 10.8 / 27.0 s | $0.0085 |

- **Below the bar.** No judge reached the pre-registered bar of AUROC 0.75, so readiness was not taken to held-out.
  This matches v1's held-out replay, where Jev and OpenAI Decisions scored 0.60.
- **Failed answers.** At medium reasoning, 8 of 90 answers failed: the model reasoned up to the 4,000-token output
  cap and returned nothing.
- **Concurrency.** One request at a time gave nearly the same medians as four (medium reasoning: 11.6 s at
  concurrency 1, 10.8 s at 4).

**Narrow operational judgments** (held-out: 232 agent commands from 80 runs, re-executed; thresholds frozen on dev;
`results/analysis/v4-narrow-heldout/`):

| | Rule | Jev | OpenAI Decisions | gpt-5.4-mini none | gpt-5.4-mini medium |
|---|---|---|---|---|---|
| J1 tests ran: balanced accuracy | 0.898 | 0.963 | 0.975 | 1.000 | 1.000 |
| J1: caught / missed runs that ran tests (calls) | 16 / 4 | 37 / 3 | 38 / 2 | 40 / 0 | 40 / 0 |
| J2 changed code reached: correct "no" (calls) | 35/37 | 43/74 | 68/74 | 58/74 | 69/74 |
| J3 output incomplete: the one truncated output caught | 1/1 | 0/2 | 0/2 | 1/2 | 1/2 |
| J1 median / p95 latency | ~0 | 0.05 / 0.09 s | 0.13 / 0.23 s | 0.58 / 0.83 s | 0.87 / 1.29 s |
| J1 cost per call | $0 | $0.00003 | $0.00005 | $0.00038 | $0.00060 |

- **J1, tests ran.**
  - The decision models ranked every case correctly (AUROC 1.000). Their dev thresholds transferred imperfectly
    and missed 2–3 of 40.
  - Against the reference LLM (medium), Jev scored −0.037 [−0.100, 0.000] and OpenAI Decisions −0.025 [−0.094,
    0.000]. Both point estimates are within the margin, but equal quality is not established.
  - The rule misses runs that print no summary, such as `pytest -q -q`.
- **J2, changed code reached.**
  - Held-out had only one failing command that reached the patched lines, so sensitivity cannot be evaluated.
  - On the 37 that did not, OpenAI Decisions matched gpt-5.4-mini at medium (92% against 93% correct "no"
    answers). Jev did not (58%).
  - On dev (3 positives, 9 calls), Jev, OpenAI Decisions and gpt-5.4-mini at medium caught all of them; without
    reasoning, gpt-5.4-mini caught 6 of 9.
- **J3, output incomplete.** The rule is right by construction, because the agent's output template prints a
  truncation or timeout notice whenever an output is incomplete. No judge improves on it.

**Faster calls are not faster or better runs** (`results/analysis/v4-e2e/E2E.md`, from the 110 saved runs):
- **How often the judgments arise.** Readiness arises once per run. J1 and J3 arise about 6.4 times per run (one
  for each command that runs Python), and J2 about 0.9 times. The agent's median active time is 33 s (mean 59 s).
- **Readiness.** A readiness call adds 0.06 s with Jev, 0.14 s with OpenAI Decisions, 0.59 s with gpt-5.4-mini
  without reasoning, and 10.8 s at medium reasoning: 33% of a median run.
- **J1 on every command.** A J1 call on every command adds 0.3, 0.8, 3.7 and 5.5 s per run respectively.
- **No speedup for this agent.** mini-SWE-agent makes none of these calls, because its own turns already contain
  the reasoning. A decision model only saves time in a harness that would otherwise call an LLM for the judgment.
- **No evidence that acting helps.** In v1, gating on readiness did not beat the unmodified agent or R. The narrow
  judgments were not connected to any gate in v4.

**Answer.**
- **Speed and cost per call.** Decision models are 4–12× faster than gpt-5.4-mini without reasoning, and 7–13×
  cheaper per call.
- **Quality, where it can be measured (J1).** They come close to the LLM, but equal quality is not established at
  the 0.05 margin.
- **Where rules suffice.** A simple rule is as good or better where the evidence states the answer literally (J3).
  On J1 the rule was the weakest option (0.898), because some test runs print no summary.
- **Readiness.** No judge is reliable at readiness, whether decision model or LLM.
- **Effect on the agent.** None of these judgments has been shown to improve the agent, so for this agent the
  faster calls do not translate into faster or better runs.

## v5: decisions during coding (a follow-up with its own budget)

**Question.** v1 to v4 looked at one moment, the agent's own submission. v5 moves the decision into the coding loop:
before each model call, a policy chooses GPT-5.4 mini's thinking level (`reasoning_effort`). If a decision model can
pick out the steps that need careful reasoning, the agent should keep high thinking's accuracy at lower cost and
runtime. Three other in-loop decisions were screened too: routing failures caused by the environment, reading more of
a truncated output, and abandoning a stalled approach.

**Setup.** The protocol is `DURING5.md`, with four amendments, each written before the data it governs. Settings
were frozen in `FREEZE5.md` (tag `freeze-v5`) before any held-out run. Full tables are in `RESULTS5.md` and
`results/analysis/v5-*/REPORT.md`. v5 had its own $100 API budget, and no v1 to v4 result changed.
- **Held fixed.** The agent, prompts, tools and coding model of v1 to v4. Limits: 250 steps, $1.00 and 3600 s per
  run, and 180 s per model request. The request cap is the same in every v5 arm, and a deviation from v1 to v4.
- **Whole runs.** Each run goes from the issue to the final patch, with no shared prefix. An arm changes only the
  thinking level of each call.
- **Arms.**
  - L, M and H: fixed low, medium and high thinking.
  - RS, rule switch: high on the first call and after a failed command or a Python run; low otherwise.
  - JS and OS: before each call, Jev or OpenAI Decisions answers whether the next step needs careful reasoning. High
    if P(yes) ≥ 0.5, low otherwise.
- **Metrics.** Solve rate (SWE-bench harness), end-to-end runtime per run, and total API cost per run, including
  decision calls and retries.
- **Statistics.** As before: tasks are the units, with 95% task-bootstrap intervals and sign-flip tests, Holm-adjusted
  over the 8 primary comparisons. The pre-registered criteria are computed by tested code (`analysis/v5_effort.py`).

### v5 development screens (used for choices, not for claims)

**Thinking level** (dev5, the 55 tasks of the v1 and v2 sets: 55 × 1 run × 6 arms = 330 runs;
`results/analysis/v5-dev/REPORT.md`):

| Arm | Solve rate | Cost $/run | Runtime s/run | High-thinking share |
|---|---|---|---|---|
| L | 0.618 | 0.027 | 26 | 0 |
| M | 0.673 | 0.069 | 64 | 0 (medium) |
| H | 0.673 | 0.093 | 84 | 1 |
| RS | 0.691 | 0.062 | 51 | 0.52 |
| JS | 0.691 | 0.100 | 77 | 0.85 |
| OS | 0.655 | 0.067 | 48 | 0.38 |

- **The rule switch looked best on dev:** +0.018 over H [−0.055, +0.109], at 0.66× its cost and 0.61× its runtime.
- **Advance.** All three switches advanced under the stage rule. Jev chose high on 87% of its dev decision calls and
  OpenAI Decisions on 47%, both inside the pre-set 10–90% band, so τ stayed at 0.5.
- **Harness timeouts.** Three `sympy__sympy-19040` patches (H, M and OS) timed out twice in the harness. By a rule
  written before the regrade, they count as unsolved.

**Reading more of a truncated output** (the 38 dev5 tasks with a truncated output in some earlier run; medium
thinking in every arm; 152 runs; `results/analysis/v5-dev-read/REPORT.md`):

| Arm | Solve rate | Cost $/run | Runtime s/run |
|---|---|---|---|
| M, control (rerun in the same queue) | 0.711 | 0.075 | 64 |
| RX, rule: show error lines from the hidden middle | 0.658 | 0.072 | 63 |
| JX, Jev decides whether to show more | 0.684 | 0.079 | 71 |
| OX, OpenAI Decisions decides | 0.684 | 0.083 | 70 |

No read arm met its bar (0.05 above M, or within 0.05 of M at lower cost), so none went to held-out.

**Failure routing and stalls** were screened offline on the 110 v1 to v4 first-submission runs
(`analysis/v5_decision_points.py`). A live screen needed the decision point in at least 20% of runs, with those runs
solved less often.
- **Environmental failures** appeared in 19% of runs, and those runs were solved *more* often (0.71 against 0.65).
- **Stall signals** appeared in 5% of runs, and in at most 9% of the runs of any v5 dev arm.
- Neither went to a live screen.

### v5 held-out: 80 fresh tasks (frozen before running)

- **Size.** 80 tasks × 1 run × 6 arms = 480 runs, all submitted and all graded. Before the run, amendment 4 changed
  the design from 40 tasks × 2 repeats to 80 × 1, at the same cost. On dev, M had disagreed with itself on only 1 of
  37 tasks run twice, so a second repeat added little.
- **Tasks.** fresh5 and fresh5b, drawn by seed and disjoint from every earlier set.

| Arm | Solve rate | Cost $/run | Runtime s/run (mean / median) | Calls per run | High-thinking share |
|---|---|---|---|---|---|
| L | 0.600 | 0.037 | 41 / 27 | 11.9 | 0 |
| **M** | **0.738** | 0.074 | 70 / 55 | 16.8 | 0 (medium) |
| H | 0.725 | 0.113 | 102 / 78 | 19.7 | 1 |
| RS | 0.662 | 0.074 | 62 / 44 | 15.3 | 0.50 |
| JS | 0.688 | 0.124 | 104 / 63 | 19.6 | 0.87 |
| OS | 0.637 | 0.071 | 61 / 41 | 14.0 | 0.44 |

**Paired comparisons** (a − b; ratios are a / b; unadjusted 95% task-bootstrap intervals):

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
| RS vs M | −0.075 [−0.150, +0.000] | 2/8 | 1.00 [0.86, 1.17] | 0.89 [0.76, 1.04] |
| JS vs M | −0.050 [−0.113, +0.000] | 1/5 | 1.69 [1.43, 1.97] | 1.49 [1.21, 1.86] |
| OS vs M | −0.100 [−0.175, −0.025] | 1/9 | 0.96 [0.84, 1.10] | 0.87 [0.75, 1.02] |

**Pre-registered criteria** (computed by `analysis/v5_effort.py`): none was met.
- **(a) No worse than H within 0.05, and cheaper and faster:** not established for RS, JS or OS.
- **(b) Better than L, at less than H's cost:** not established for any switch.
- **Decision-model bar** (beat RS on one metric, lose on none): passed by neither JS nor OS.
- **Tests.** Holm-adjusted p is at least 0.73 for every primary comparison. The OS vs M interval excludes 0, but it is
  a secondary, unadjusted comparison.

### What v5 shows, and what it does not

- **Fixed medium thinking was the best point tested.** It solved as many tasks as fixed high at 0.65× the cost and
  0.68× the runtime, and 0.138 more than fixed low.
- **The switches we tested did not beat it.**
  - RS and OS cost about what M cost and solved 0.075 and 0.100 fewer tasks. About half their calls ran at low
    thinking (84 to 126 reasoning tokens per call) and half at high (246 to 343), where M averaged 254. Mixing low
    and high was not a substitute for steady medium thinking.
  - The losses were on mid-difficulty tasks (15 min to 1 h): M 0.700, RS 0.600, OS 0.550.
  - JS answered "needs careful reasoning" on 87% of calls, so it behaved like H, at 1.10× H's cost.
- **Neither decision model beat the rule switch.**
- **The dev screen did not carry over.** RS led H by 0.018 on dev and trailed it by 0.062 on held-out. With one run
  per task, arms differ on only a few tasks (26 of the 80 held-out tasks split the arms), so gaps of a few points do
  not transfer.
- **Decision calls were cheap and reliable:** about $0.001 and 1.2 s (JS) or 2.3 s (OS) per run, with no errors in
  2,687 held-out calls. The switches' costs came from the coding model's thinking, not from the decisions.
- **What this does not show.** It does not show that decision models cannot help during coding.
  - Only low/high switching was tested, with one question wording and one pre-registered threshold. A medium/high
    switch, tuned thresholds, other questions, other models and other scaffolds were not.
  - With 80 tasks and one run each, solve-rate intervals are ±0.06 to ±0.10 wide, so effects of a few points in
    either direction cannot be ruled out.
- **The same pattern as v1, at a second decision point.** A decision model choosing the action did not beat a simple
  fixed policy.

**v5 spend.** $74.24 of its own $100 budget, over 967 runs: smoke $0.16 (5 runs), dev screen $22.97 (330), read-more
screen $11.75 (152), held-out $39.37 (480). API cost counts every coding-model call at list price and every billed
decision call.

## Integrity, cost and limitations

**Integrity.**
- Fork fidelity held on every branch: v1 357/357, plus every v2 branch.
- The agent's container was unchanged after every check (v1 269/269).
- The critic modified its own clone in 1 of 40 eval2 reviews. That was its clone only; the agent's patch was never
  touched.
- No reference patch, hidden test or harness test log reached any policy or the author's analysis, in v1 to v5. Only
  pass/fail verdicts were read.
- **Final audit.** Before submission, an independent pass checked every headline number and citation against the
  analysis outputs and raw ledgers. It found the following, all corrected in this version:
  - stated freeze times later than the files' timestamps (the order, freeze before run, was always right);
  - a "gains only on harder tasks" claim that held on eval2 but not on v1 held-out;
  - v1 per-call decision costs stated 2–3× too high;
  - small rounding slips.

**Spend.** API spend for v1 to v4 was $70.42, under the $80 code-enforced cap. v5 was tracked separately: $74.24 of
its own $100 budget (see its section).

| Phase (v1 to v4) | API |
|---|---|
| v1 | $21.95 |
| dev2 screening | $13.38 |
| v2 smoke | $0.72 |
| eval2 | $19.07 |
| v3 screen (smoke, reviewer arms, coder arm) | $12.09 |
| v4 judgments (readiness dev $1.13, narrow dev $0.95, narrow held-out $1.13) | $3.21 |

**Correction (found during v3).** v2's ledger left the critic's final verdict turn out of the critic's cost, because
that turn ends without a tool call. mini-swe-agent's own counter included it.
- **Spend.** v2's critic spend was understated by $0.60 in total (dev2, eval2 and the v2 smoke run); the figures above are corrected. The code now
  counts that turn, and the $80 cap uses the larger of the two counts.
- **Policy costs.** The eval2 policy costs of K, K0, RK and E2 rose by about $0.01 per run (tables above
  corrected). No resolve rate or test result changed.
- **What was left as recorded.** The dev2 screening report (`results/analysis/dev2/REPORT.md`) is kept as it was
  generated.

Compute was one AWS m7i.4xlarge for about 11 hours for v1 to v4, roughly $9.50, and about 5.5 more hours for v5. It
is stopped when idle.

**Limitations.**
- **Sample size.** 20 tasks per evaluation set in v1 and v2; only large effects are detectable, and the nulls are
  weak evidence. v5's held-out set had 80 tasks with one run each, with intervals of about ±0.06 to ±0.10.
- **v5 scope.** Only low/high thinking switches at one threshold reached held-out. Reading more was screened on dev
  only, and failure routing and stall handling never reached a live test.
- **One model family.** The main experiments used one coding model, and the v2 critic was the same model. The
  stronger model (gpt-5.4) was screened only on dev2, as reviewer and as coder, not on a fresh set.
- **τ.** v1's τ could not be calibrated, because every dev checkpoint was correct.
- **Heuristics.** Trajectory and probe classification are heuristic.
- **Post-hoc pooling.** The pooled R − A estimate is post hoc.
- **Noisy labels.** Hidden-test grading has its own noise.
