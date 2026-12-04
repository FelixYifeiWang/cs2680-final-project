# v3 screen: a stronger reviewer versus a stronger coder (written before any v3 run)

Written 2026-12-03, before any v3 API call. The v1 and v2 experiments, their freezes and every raw result are
unchanged. v3 writes only to new phases (`smoke3`, `dev2-sr`, `dev2-sc`, and `eval3` only if the rule below
advances an arm).

## Question

Does a stronger model help more as a **reviewer guiding the original coder** than as the **coder itself**? And does
either beat R, the single-agent continuation baseline? The comparison counts every review, tool and repair cost.

## Models (IDs and prices checked 2026-12-03)

| Role | Model | Price per 1M tokens (input / cached / output) |
|---|---|---|
| Original coder (all repairs) | `gpt-5.4-mini-2026-03-17` | $0.75 / $0.075 / $4.50 |
| Stronger model | `gpt-5.4-2026-03-05` | $2.50 / $0.25 / $15.00 |

- **Why gpt-5.4.** It is the same family and generation as the coder, and it is listed by `/v1/models`. Its prices
  come from developers.openai.com/api/docs/pricing (standard tier, prompts up to 272K tokens). Every price is
  3.33× the coder's.
- **Why not a newer model.** A newer generation (gpt-5.5, gpt-6.x) would also change tool-calling behaviour and
  verbosity, so the comparison would no longer isolate the model's strength.

## Arms on dev2 (10 tasks × 2 repeats; the same 20 paused first submissions as v2)

| Arm | What changes | Repairs by | Policy cost counted |
|---|---|---|---|
| **KS** | K's protocol with gpt-5.4 as the critic | gpt-5.4-mini | prefix + strong critic + repair |
| **RKS** | RK's protocol with gpt-5.4 as the critic | gpt-5.4-mini | prefix + strong critic + repair |
| **AS** | gpt-5.4 as the coder in the unmodified agent (new prefixes, accept first submission) | none | prefix |

- **Reviewer protocol, fixed.** The critic's prompt (verbatim arXiv:2610.34577 App. E.4), its tools (one bash tool
  in a throwaway clone), its 40-step and 1200 s limits, its JSON verdict, and the feedback template and return
  path (K: return only on an objection; RK: always return once) are all identical to v2.
- **The critic's cost cap** is scaled by the price ratio, from $0.40 to $1.33. This keeps the token budget
  identical.
- **Nothing else changes.** The coder's configuration differs only in the model name: the same upstream
  `swebench.yaml`, `reasoning_effort: medium`, 250 steps, the $1.00 per-run cost limit, and 3600 s.
- **Comparison arms already run** on dev2 from the same paused states:
  - A: 0.50 (one attempt at about $0.09).
  - R: 0.60 (about $0.17 per run).
  - R2: 0.60, close in cost to the strong arms (about $0.29).
  - K: 0.50, which is KS with the mini critic.
  - RK: 0.55, which is RKS with the mini critic.

  KS − K and RKS − RK isolate reviewer capability. AS has its own new prefixes.

## Budget

API spend before v3 is $54.52 of the $80 limit, which `gate.run2.GLOBAL_CAP` enforces across every phase, so $25.48
remains.

| Phase | Cap | Expected |
|---|---|---|
| `smoke3`, `smoke3-sc` (one unit each) | $2 together | under $1 |
| `dev2-sr` | $7 | about $4 |
| `dev2-sc` | $9 | about $6 |

The fresh evaluation gets only what remains.

## Screening rule (decided now; applied mechanically to dev2)

An arm **advances** to a fresh-task evaluation only if all of these hold:
1. **Resolve rate.** Its dev2 task-level resolve rate (repeats averaged) is at least **R + 0.10**, that is at least
   0.70. 0.05 is a single run on dev2 and within run-to-run noise.
2. **Harm.** It turns at most one first submission that was correct into a wrong final patch. This applies to KS
   and RKS.
3. **Budget.** The remaining budget covers the evaluation below at the dev2 per-run costs, with a 20% margin.

If more than one arm qualifies, only the one with the higher rate advances, and a tie goes to the cheaper one. If none
qualifies, v3 stops at the screen and reports why.

## Fresh evaluation (only if an arm advances)

- **Tasks.** eval3 is 20 tasks drawn by `gate.tasks3` (seed 2682) exactly as eval2 was drawn: quota (8, 10, 2), at most
  6 per repository. They exclude every earlier list (dev, heldout, reserve, dev2, eval2). They are drawn before any
  eval3 run.
- **Arms.** A and R with gpt-5.4-mini, plus the advanced arm, with 2 repeats if the budget allows and 1 otherwise.
- **Freeze.** `FREEZE3.md` records the code commit and configuration before the first eval3 call.
- **Primary contrast.** The advanced arm − R: exact paired sign-flip test over tasks and a 95% task bootstrap CI. It
  is the only primary contrast, so it gets no Holm correction.
- **Secondary.** Arm − A, cost and time.

## Reporting rules

- Every v3 number is labelled as a dev2 screen or a fresh evaluation. A dev2 screen is not a held-out result.
- An unsolved task is reported as unsolved by these runs only. Whether a model could solve it is not established
  here.
