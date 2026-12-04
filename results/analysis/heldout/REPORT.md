# Analysis: heldout

Runs: 320; tasks: 20; ungraded runs: 0; branch errors: 0.

## Per configuration (task-level means; tasks are the units)

| Config | Tasks | Resolve rate | Cost $/run (median, p90) | Time s/run (median, p90) | Continued | Fallback |
|---|---|---|---|---|---|---|
| A | 20 | 0.650 | 0.071 (0.042, 0.154) | 87 (33, 100) | 0/40 | 0 |
| R | 20 | 0.725 | 0.154 (0.120, 0.263) | 146 (91, 164) | 40/40 | 0 |
| B-jev | 20 | 0.700 | 0.140 (0.056, 0.359) | 142 (45, 228) | 16/40 | 1 |
| B-oai | 20 | 0.675 | 0.141 (0.058, 0.276) | 133 (48, 218) | 19/40 | 0 |
| C-jev | 20 | 0.650 | 0.118 (0.051, 0.255) | 143 (51, 242) | 15/40 | 0 |
| C-oai | 20 | 0.675 | 0.120 (0.045, 0.322) | 147 (49, 302) | 13/40 | 0 |
| D-jev | 20 | 0.675 | 0.106 (0.051, 0.239) | 133 (57, 182) | 14/40 | 0 |
| D-oai | 20 | 0.650 | 0.119 (0.046, 0.309) | 146 (51, 209) | 13/40 | 0 |

## Primary: D - C resolve rate, per provider

| Contrast | Tasks | Mean diff | 95% CI (task bootstrap) | Sign-flip p | Holm p |
|---|---|---|---|---|---|
| D-jev - C-jev | 20 | 0.025 | [0.000, 0.075] | 1.000 | 1.000 |
| D-oai - C-oai | 20 | -0.025 | [-0.075, 0.000] | 1.000 | 1.000 |

Cross-provider difference (D-C)jev - (D-C)oai: 0.050 [0.000, 0.125] over 20 tasks (estimate only).

## Secondary contrasts (estimates; no significance claims)

| Contrast | Tasks | Resolve diff [95% CI] | Cost diff $ [95% CI] | Time diff s [95% CI] |
|---|---|---|---|---|
| B-jev - A | 20 | 0.050 [0.000, 0.125] | 0.069 [0.033, 0.109] | 55 [24, 94] |
| B-oai - A | 20 | 0.025 [0.000, 0.075] | 0.069 [0.029, 0.119] | 46 [20, 77] |
| C-jev - B-jev | 20 | -0.050 [-0.125, 0.000] | -0.021 [-0.056, 0.014] | 1 [-30, 33] |
| C-oai - B-oai | 20 | 0.000 [0.000, 0.000] | -0.021 [-0.038, -0.006] | 14 [-0, 29] |
| D-jev - B-jev | 20 | -0.025 [-0.075, 0.000] | -0.034 [-0.068, -0.005] | -8 [-33, 13] |
| D-oai - B-oai | 20 | -0.025 [-0.075, 0.000] | -0.022 [-0.042, -0.004] | 13 [-8, 43] |
| R - A | 20 | 0.075 [0.000, 0.150] | 0.083 [0.062, 0.105] | 59 [45, 74] |
| B-jev - R | 20 | -0.025 [-0.075, 0.000] | -0.014 [-0.052, 0.026] | -4 [-36, 33] |
| B-oai - R | 20 | -0.050 [-0.125, 0.000] | -0.013 [-0.057, 0.035] | -13 [-42, 18] |
| C-jev - R | 20 | -0.075 [-0.150, 0.000] | -0.035 [-0.065, -0.005] | -4 [-29, 23] |
| C-oai - R | 20 | -0.050 [-0.125, 0.000] | -0.034 [-0.074, 0.007] | 1 [-36, 43] |
| D-jev - R | 20 | -0.050 [-0.125, 0.000] | -0.048 [-0.075, -0.022] | -13 [-37, 14] |
| D-oai - R | 20 | -0.075 [-0.150, 0.000] | -0.035 [-0.073, 0.006] | 0 [-38, 54] |

## Continues against checkpoint labels (runs)

| Config | Continued | Helpful (wrong to right) | Harmful (right to wrong) | Neutral |
|---|---|---|---|---|
| R | 40 | 3 | 0 | 37 |
| B-jev | 16 | 2 | 0 | 14 |
| B-oai | 19 | 1 | 0 | 18 |
| C-jev | 15 | 0 | 0 | 15 |
| C-oai | 13 | 1 | 0 | 12 |
| D-jev | 14 | 1 | 0 | 13 |
| D-oai | 13 | 0 | 0 | 13 |

Boundary, tests run after the last edit = True: D-jev - C-jev 0.050 (10 tasks); D-oai - C-oai 0.000 (10 tasks) (estimate only).

Boundary, tests run after the last edit = False: D-jev - C-jev 0.000 (15 tasks); D-oai - C-oai -0.033 (15 tasks) (estimate only).

## Replay on identical saved states (decision level; research only)

| Provider | Arm | States | Accuracy at tau (task mean) | AUROC of P(ready) [95% CI, task-clustered] | Regret vs best check |
|---|---|---|---|---|---|
| jev | B | 40 | 0.575 | 0.598 [0.320, 0.880] |  |
| jev | C | 40 | 0.675 | 0.574 [0.304, 0.832] | 0.120 |
| jev | D | 40 | 0.665 | 0.624 [0.368, 0.870] | 0.130 |

jev: replay D - C decision accuracy -0.010 [-0.185, 0.165], sign-flip p 1.000 over 20 tasks.
| oai | B | 40 | 0.575 | 0.606 [0.354, 0.823] |  |
| oai | C | 40 | 0.625 | 0.673 [0.434, 0.881] | 0.075 |
| oai | D | 40 | 0.675 | 0.701 [0.461, 0.897] | 0.025 |

oai: replay D - C decision accuracy 0.050 [0.000, 0.125], sign-flip p 0.500 over 20 tasks.
