# v3 screen on dev2: stronger reviewer versus stronger coder

Phases: dev2 (A, R, R2, K, RK), dev2-sr (KS, RKS), dev2-sc (AS). Runs 160; ungraded 0; branch errors 0. This is a development-set screen, not a held-out result.

| Arm | Tasks | Resolve rate | Policy cost $/run | Policy time s/run | Returned | Helpful | Harmful |
|---|---|---|---|---|---|---|---|
| A | 10 | 0.500 | 0.086 | 57 | 0/20 | 0 | 0 |
| R | 10 | 0.600 | 0.174 | 120 | 20/20 | 2 | 0 |
| R2 | 10 | 0.600 | 0.287 | 205 | 20/20 | 2 | 0 |
| K | 10 | 0.500 | 0.174 | 160 | 5/20 | 1 | 1 |
| RK | 10 | 0.550 | 0.209 | 185 | 20/20 | 1 | 0 |
| KS | 10 | 0.600 | 0.293 | 204 | 8/20 | 2 | 0 |
| RKS | 10 | 0.600 | 0.356 | 232 | 20/20 | 2 | 0 |
| AS | 10 | 0.600 | 0.264 | 144 | 0/20 | n/a | n/a |

## Contrasts (estimates only; tasks are units)

| Contrast | Tasks | Resolve diff [95% CI] | Cost diff $/run |
|---|---|---|---|
| KS - K | 10 | 0.100 [0.000, 0.300] | 0.118 |
| RKS - RK | 10 | 0.050 [0.000, 0.150] | 0.147 |
| KS - R | 10 | 0.000 [0.000, 0.000] | 0.118 |
| RKS - R | 10 | 0.000 [0.000, 0.000] | 0.181 |
| AS - R | 10 | 0.000 [0.000, 0.000] | 0.089 |
| KS - R2 | 10 | 0.000 [-0.150, 0.150] | 0.005 |
| RKS - R2 | 10 | 0.000 [-0.150, 0.150] | 0.068 |
| AS - R2 | 10 | 0.000 [-0.150, 0.150] | -0.024 |
| AS - A | 10 | 0.100 [0.000, 0.250] | 0.178 |
| KS - A | 10 | 0.100 [0.000, 0.250] | 0.207 |

## The two critics on the same paused first submissions

| Critic | Reviews | Objects on wrong first submissions | Objects on correct ones | Cost per review | Time per review | Hit a limit |
|---|---|---|---|---|---|---|
| gpt-5.4-mini (K, RK) | 20 | 4/10 | 1/10 | $0.058 | 80 s | 0 |
| gpt-5.4 (KS, RKS) | 20 | 6/10 | 2/10 | $0.165 | 123 s | 0 |

## Per task (mean over repeats)

| Task | A | R | R2 | K | RK | KS | RKS | AS |
|---|---|---|---|---|---|---|---|---|
| `astropy__astropy-13398` | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| `django__django-11179` | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| `django__django-11790` | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| `django__django-13741` | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| `matplotlib__matplotlib-23299` | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| `pylint-dev__pylint-8898` | 0.00 | 0.00 | 0.50 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| `scikit-learn__scikit-learn-12973` | 0.50 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| `sphinx-doc__sphinx-8551` | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| `sympy__sympy-12489` | 0.50 | 1.00 | 0.50 | 0.00 | 0.50 | 1.00 | 1.00 | 1.00 |
| `sympy__sympy-22456` | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |

## Screening rule (SCREEN3.md)

R = 0.600; threshold 0.700. Remaining API budget at the time of the screen (before v4) $12.78.

- KS: rate 0.600 (below threshold); harmful returns 0 (ok); eval3 estimate $15.24 (2 repeats) / $7.62 (1 repeat), affordable at 1 repeat(s).
- RKS: rate 0.600 (below threshold); harmful returns 0 (ok); eval3 estimate $17.76 (2 repeats) / $8.88 (1 repeat), affordable at 1 repeat(s).
- AS: rate 0.600 (below threshold); harmful returns n/a (ok); eval3 estimate $17.51 (2 repeats) / $8.76 (1 repeat), affordable at 1 repeat(s).

**Outcome: no arm meets the rule; v3 stops at the screen.**
