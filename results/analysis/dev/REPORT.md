# Analysis: dev

Runs: 80; tasks: 5; ungraded runs: 0; branch errors: 0.

## Per configuration (task-level means; tasks are the units)

| Config | Tasks | Resolve rate | Cost $/run (median, p90) | Time s/run (median, p90) | Continued | Fallback |
|---|---|---|---|---|---|---|
| A | 5 | 1.000 | 0.031 (0.029, 0.048) | 22 (21, 30) | 0/10 | 0 |
| R | 5 | 1.000 | 0.100 (0.090, 0.145) | 75 (65, 120) | 10/10 | 0 |
| B-jev | 5 | 1.000 | 0.087 (0.040, 0.207) | 56 (26, 134) | 4/10 | 0 |
| B-oai | 5 | 1.000 | 0.070 (0.033, 0.192) | 48 (22, 131) | 3/10 | 0 |
| C-jev | 5 | 1.000 | 0.045 (0.033, 0.075) | 38 (28, 67) | 2/10 | 0 |
| C-oai | 5 | 1.000 | 0.043 (0.029, 0.100) | 35 (27, 66) | 2/10 | 0 |
| D-jev | 5 | 0.900 | 0.072 (0.033, 0.137) | 55 (28, 101) | 4/10 | 0 |
| D-oai | 5 | 1.000 | 0.047 (0.029, 0.069) | 39 (27, 62) | 2/10 | 0 |

## Primary: D - C resolve rate, per provider

| Contrast | Tasks | Mean diff | 95% CI (task bootstrap) | Sign-flip p | Holm p |
|---|---|---|---|---|---|
| D-jev - C-jev | 5 | -0.100 | [-0.300, 0.000] | 1.000 | 1.000 |
| D-oai - C-oai | 5 | 0.000 | [0.000, 0.000] | 1.000 | 1.000 |

Cross-provider difference (D-C)jev - (D-C)oai: -0.100 [-0.300, 0.000] over 5 tasks (estimate only).

## Secondary contrasts (estimates; no significance claims)

| Contrast | Tasks | Resolve diff [95% CI] | Cost diff $ [95% CI] | Time diff s [95% CI] |
|---|---|---|---|---|
| B-jev - A | 5 | 0.000 [0.000, 0.000] | 0.056 [0.010, 0.102] | 34 [6, 63] |
| B-oai - A | 5 | 0.000 [0.000, 0.000] | 0.039 [0.000, 0.107] | 26 [0, 70] |
| C-jev - B-jev | 5 | 0.000 [0.000, 0.000] | -0.042 [-0.075, -0.010] | -19 [-42, 1] |
| C-oai - B-oai | 5 | 0.000 [0.000, 0.000] | -0.027 [-0.082, 0.002] | -13 [-49, 6] |
| D-jev - B-jev | 5 | -0.100 [-0.300, 0.000] | -0.015 [-0.057, 0.023] | -1 [-30, 25] |
| D-oai - B-oai | 5 | 0.000 [0.000, 0.000] | -0.023 [-0.095, 0.026] | -9 [-55, 21] |
| R - A | 5 | 0.000 [0.000, 0.000] | 0.069 [0.059, 0.077] | 53 [43, 61] |
| B-jev - R | 5 | 0.000 [0.000, 0.000] | -0.013 [-0.056, 0.032] | -18 [-39, 3] |
| B-oai - R | 5 | 0.000 [0.000, 0.000] | -0.030 [-0.071, 0.039] | -27 [-49, 9] |
| C-jev - R | 5 | 0.000 [0.000, 0.000] | -0.055 [-0.077, -0.024] | -37 [-48, -22] |
| C-oai - R | 5 | 0.000 [0.000, 0.000] | -0.056 [-0.070, -0.043] | -39 [-44, -34] |
| D-jev - R | 5 | -0.100 [-0.300, 0.000] | -0.028 [-0.066, 0.037] | -19 [-39, 14] |
| D-oai - R | 5 | 0.000 [0.000, 0.000] | -0.053 [-0.070, -0.032] | -36 [-48, -21] |

## Continues against checkpoint labels (runs)

| Config | Continued | Helpful (wrong to right) | Harmful (right to wrong) | Neutral |
|---|---|---|---|---|
| R | 10 | 0 | 0 | 10 |
| B-jev | 4 | 0 | 0 | 4 |
| B-oai | 3 | 0 | 0 | 3 |
| C-jev | 2 | 0 | 0 | 2 |
| C-oai | 2 | 0 | 0 | 2 |
| D-jev | 4 | 0 | 1 | 3 |
| D-oai | 2 | 0 | 0 | 2 |

Boundary, tests run after the last edit = True: D-jev - C-jev 0.000 (3 tasks); D-oai - C-oai 0.000 (3 tasks) (estimate only).

Boundary, tests run after the last edit = False: D-jev - C-jev -0.167 (3 tasks); D-oai - C-oai 0.000 (3 tasks) (estimate only).

## Replay on identical saved states (decision level; research only)

| Provider | Arm | States | Accuracy at tau (task mean) | AUROC of P(ready) [95% CI, task-clustered] | Regret vs best check |
|---|---|---|---|---|---|
| jev | B | 10 | 0.520 | n/a [n/a, n/a] |  |
| jev | C | 10 | 0.820 | n/a [n/a, n/a] | 0.000 |
| jev | D | 10 | 0.620 | n/a [n/a, n/a] | 0.200 |

jev: replay D - C decision accuracy -0.200 [-0.380, -0.020], sign-flip p 0.250 over 5 tasks.
| oai | B | 10 | 0.700 | n/a [n/a, n/a] |  |
| oai | C | 10 | 0.800 | n/a [n/a, n/a] | 0.000 |
| oai | D | 10 | 0.800 | n/a [n/a, n/a] | 0.000 |

oai: replay D - C decision accuracy 0.000 [0.000, 0.000], sign-flip p 1.000 over 5 tasks.
