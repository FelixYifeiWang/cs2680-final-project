# Results (freeze v1, 2026-12-03)

**Data.** 20 held-out SWE-bench Verified tasks × 2 repeats × 8 configurations = 320 end-to-end runs. Every final and
checkpoint patch was graded by the SWE-bench harness: 182 distinct patches, 0 harness errors. Settings were frozen
before any held-out run (see `FREEZE.md`, code hash `d58cc3e0…`).

**Statistics.** Tasks are the units. Repeats are averaged within a task. Intervals are 95% task-level bootstrap.
The full report, with every contrast, is in `results/analysis/heldout/REPORT.md`; per-run rows are in `runs.csv`.

## Headline

Letting the decision model choose the extra check (D) did not beat a fixed rule (C) with either provider. The two
providers point in opposite directions, and each difference amounts to one task-repeat.

| Primary contrast | Tasks | D − C resolve rate | 95% CI | Sign-flip p | Holm p |
|---|---|---|---|---|---|
| Jev | 20 | +0.025 | [0.000, 0.075] | 1.00 | 1.00 |
| OpenAI Decisions | 20 | −0.025 | [−0.075, 0.000] | 1.00 | 1.00 |

## All configurations

| Config | Resolve rate | Policy cost $/run (mean; median, p90) | Policy time s/run (mean; median, p90) | Continued |
|---|---|---|---|---|
| A unmodified | 0.650 | 0.071 (0.042, 0.154) | 87 (33, 100) | 0/40 |
| R reject once (published) | 0.725 | 0.154 (0.120, 0.263) | 146 (91, 164) | 40/40 |
| B-jev judge only | 0.700 | 0.140 (0.056, 0.359) | 142 (45, 228) | 16/40 |
| B-oai judge only | 0.675 | 0.141 (0.058, 0.276) | 133 (48, 218) | 19/40 |
| C-jev rule check | 0.650 | 0.118 (0.051, 0.255) | 143 (51, 242) | 15/40 |
| C-oai rule check | 0.675 | 0.120 (0.045, 0.322) | 147 (49, 302) | 13/40 |
| D-jev model check | 0.675 | 0.106 (0.051, 0.239) | 133 (57, 182) | 14/40 |
| D-oai model check | 0.650 | 0.119 (0.046, 0.309) | 146 (51, 209) | 13/40 |

**Gate behaviour against the graded checkpoints.**
- Continues fixed a wrong patch in 3 R runs, 2 B-jev runs, and 1 run each of B-oai, C-oai and D-jev.
- No held-out continue broke a correct patch. In dev, one D-jev continue did.
- Every other continue spent budget without changing the outcome.

**Against the published baseline.** R reproduces the "Reject completion (automated)" gate from arXiv:2610.34577. No
judged gate beat it on resolve rate: every B, C and D minus R estimate is between −0.075 and −0.025. R also costs the
most: +$0.083 per run over A, with CI [0.062, 0.105].

**Cost and time.** Every gate costs more than A, because continues buy more agent steps. Each run is charged its
shared prefix plus its own branch, under the same rule for all configurations. Judging and checks themselves are
cheap:

| Component | Cost or time |
|---|---|
| Jev decision call | about $0.00009 |
| OpenAI Decisions call | about $0.00016 |
| A check, including commit and sandbox start | about 4–10 s |

## Decision quality on identical saved states (replay; research-only cost)

Each provider judged the 40 gate-1 states 5 times per arm and per check. All three candidate checks ran once per
state, which gives each arm's regret against the best check.

| Provider | Arm | Accuracy at τ = 0.5 | AUROC of P(ready) [95% CI, task-clustered] | Regret vs best check |
|---|---|---|---|---|
| Jev | B | 0.575 | 0.598 [0.320, 0.880] | — |
| Jev | C | 0.675 | 0.574 [0.304, 0.832] | 0.120 |
| Jev | D | 0.665 | 0.624 [0.368, 0.870] | 0.130 |
| OpenAI | B | 0.575 | 0.606 [0.354, 0.823] | — |
| OpenAI | C | 0.625 | 0.673 [0.434, 0.881] | 0.075 |
| OpenAI | D | 0.675 | 0.701 [0.461, 0.897] | 0.025 |

Both judges separate correct from incorrect patches only weakly, and every interval spans 0.5. For OpenAI, adding a
check, and especially a model-chosen one, moves the estimates the expected way. The difference is not significant:
D − C accuracy is 0.05 [0.00, 0.125], with sign-flip p = 0.5. Jev shows no such pattern.

## Integrity and fidelity

- **Fork fidelity:** 357 of 357 branches restored with an identical filesystem manifest and next-request payload.
- **Check isolation:** in 269 of 269 checks, the agent's container was unchanged afterwards.
- **Pinned models:** every decision call was served by the pinned `jev-1.14.0` or `gpt-6-luna`.
- **Future commits:** 2 dev containers, both from pytest images, had future commits reachable. Both were sanitized
  before the agent started. No held-out container had any.
- **Evaluator-only information:** none was used by agents, judges or checks. Harness test logs were not read and are
  not in the repository.

**Caveats.**
- Five held-out prefixes left processes running at the pause, which a snapshot cannot carry. Three were zombie
  processes. The two sympy-19040 ones were inline repro scripts that outlived mini's 60 s command timeout. None
  changes files.
- One prefix, astropy-12907 r1, spent 1231 s inside model calls, apparently API stalls and retries. It is shared by
  all configurations of that unit, so it does not bias the paired contrasts.

## Limitations

- **Small sample.** 20 tasks and 2 repeats can detect only large effects. The nulls are weak evidence of no effect.
- **τ was not calibrated.** All 10 dev checkpoints were correct, so τ stayed at the pre-registered 0.5. A sensitivity
  analysis over τ on the replay data would be descriptive only.
- **One coding model** (GPT-5.4 mini) and one scaffold.
- **Heuristic trajectory facts.** Edit, test and repro detection is a heuristic, which affects C's rule and the packet.
- **R's message delivery** was adapted: it arrives as the submit command's tool result, not as a user turn.
- **Unpinned alias.** `gpt-6-luna` has no dated snapshot. It was logged on every call and never changed.

## Spend

| Phase | API | Wall clock |
|---|---|---|
| Smoke (1 task) | $0.19 | 2 min |
| Dev (5 × 2) | $2.80 | 7 min |
| Held-out (20 × 2) | $18.96 | 88 min, plus grading |
| **Total** | **$21.95** | |

Of the API total, research-only replay calls were $0.17. The EC2 m7i.4xlarge ran about 2.5 h, roughly $2, plus
storage.
