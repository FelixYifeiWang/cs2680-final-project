# Analysis: heldout

Runs: 80; tasks: 10; ungraded runs: 0; branch errors: 0.

## Per configuration (task-level means; tasks are the units)

| Config | Tasks | Resolve rate | Cost $/run (median, p90) | Time s/run (median, p90) | Continued | Fallback |
|---|---|---|---|---|---|---|
| A | 10 | 0.700 | 0.059 (0.036, 0.154) | 49 (31, 104) | 0/10 | 0 |
| R | 10 | 0.700 | 0.133 (0.087, 0.224) | 101 (70, 160) | 10/10 | 0 |
| B-jev | 10 | 0.700 | 0.092 (0.036, 0.187) | 68 (35, 170) | 2/10 | 0 |
| B-oai | 10 | 0.700 | 0.158 (0.054, 0.331) | 117 (46, 232) | 5/10 | 0 |
| C-jev | 10 | 0.700 | 0.084 (0.036, 0.212) | 74 (46, 161) | 2/10 | 0 |
| C-oai | 10 | 0.700 | 0.113 (0.036, 0.264) | 95 (47, 191) | 4/10 | 0 |
| D-jev | 10 | 0.700 | 0.087 (0.036, 0.178) | 78 (44, 173) | 3/10 | 0 |
| D-oai | 10 | 0.700 | 0.138 (0.036, 0.282) | 109 (45, 208) | 4/10 | 0 |

## Primary: D - C resolve rate, per provider

| Contrast | Tasks | Mean diff | 95% CI (task bootstrap) | Sign-flip p | Holm p |
|---|---|---|---|---|---|
| D-jev - C-jev | 10 | 0.000 | [0.000, 0.000] | 1.000 | 1.000 |
| D-oai - C-oai | 10 | 0.000 | [0.000, 0.000] | 1.000 | 1.000 |

Cross-provider difference (D-C)jev - (D-C)oai: 0.000 [0.000, 0.000] over 10 tasks (estimate only).

## Secondary contrasts (estimates; no significance claims)

| Contrast | Tasks | Resolve diff [95% CI] | Cost diff $ [95% CI] | Time diff s [95% CI] |
|---|---|---|---|---|
| B-jev - A | 10 | 0.000 [0.000, 0.000] | 0.033 [0.000, 0.081] | 19 [0, 44] |
| B-oai - A | 10 | 0.000 [0.000, 0.000] | 0.099 [0.011, 0.245] | 68 [9, 167] |
| C-jev - B-jev | 10 | 0.000 [0.000, 0.000] | -0.008 [-0.048, 0.023] | 6 [-14, 23] |
| C-oai - B-oai | 10 | 0.000 [0.000, 0.000] | -0.045 [-0.132, 0.005] | -22 [-84, 16] |
| D-jev - B-jev | 10 | 0.000 [0.000, 0.000] | -0.005 [-0.028, 0.010] | 10 [2, 21] |
| D-oai - B-oai | 10 | 0.000 [0.000, 0.000] | -0.020 [-0.079, 0.022] | -8 [-59, 29] |
| R - A | 10 | 0.000 [0.000, 0.000] | 0.073 [0.037, 0.119] | 52 [28, 82] |
| B-jev - R | 10 | 0.000 [0.000, 0.000] | -0.040 [-0.104, 0.026] | -33 [-72, 4] |
| B-oai - R | 10 | 0.000 [0.000, 0.000] | 0.025 [-0.055, 0.140] | 16 [-39, 95] |
| C-jev - R | 10 | 0.000 [0.000, 0.000] | -0.049 [-0.106, 0.005] | -27 [-66, 9] |
| C-oai - R | 10 | 0.000 [0.000, 0.000] | -0.020 [-0.059, 0.017] | -6 [-32, 17] |
| D-jev - R | 10 | 0.000 [0.000, 0.000] | -0.045 [-0.102, 0.005] | -23 [-61, 11] |
| D-oai - R | 10 | 0.000 [0.000, 0.000] | 0.005 [-0.048, 0.069] | 8 [-26, 45] |

## Continues against checkpoint labels (runs)

| Config | Continued | Helpful (wrong to right) | Harmful (right to wrong) | Neutral |
|---|---|---|---|---|
| R | 10 | 0 | 0 | 10 |
| B-jev | 2 | 0 | 0 | 2 |
| B-oai | 5 | 0 | 0 | 5 |
| C-jev | 2 | 0 | 0 | 2 |
| C-oai | 4 | 0 | 0 | 4 |
| D-jev | 3 | 0 | 0 | 3 |
| D-oai | 4 | 0 | 0 | 4 |

Boundary, tests run after the last edit = True: D-jev - C-jev 0.000 (2 tasks); D-oai - C-oai 0.000 (2 tasks) (estimate only).

Boundary, tests run after the last edit = False: D-jev - C-jev 0.000 (8 tasks); D-oai - C-oai 0.000 (8 tasks) (estimate only).

## Replay on identical saved states (decision level; research only)

| Provider | Arm | States | Accuracy at tau (task mean) | AUROC of P(ready) [95% CI, task-clustered] | Regret vs best check |
|---|---|---|---|---|---|
| jev | B | 10 | 0.640 | 0.452 [0.000, 1.000] |  |
| jev | C | 10 | 0.700 | 0.476 [0.000, 1.000] | 0.000 |
| jev | D | 10 | 0.660 | 0.524 [0.000, 1.000] | 0.040 |

jev: replay D - C decision accuracy -0.040 [-0.120, 0.000], sign-flip p 1.000 over 10 tasks.
| oai | B | 10 | 0.400 | 0.333 [0.000, 0.833] |  |
| oai | C | 10 | 0.500 | 0.429 [0.062, 0.857] | 0.000 |
| oai | D | 10 | 0.500 | 0.476 [0.082, 0.875] | 0.000 |

oai: replay D - C decision accuracy 0.000 [0.000, 0.000], sign-flip p 1.000 over 10 tasks.
