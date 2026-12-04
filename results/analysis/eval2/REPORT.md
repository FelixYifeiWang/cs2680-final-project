# Analysis: eval2 (eval2)

Runs 320; tasks 20; ungraded 0; branch errors 0.

| Config | Tasks | Resolve rate | Policy cost $/run (median, p90) | Policy time s/run (median, p90) | Returned to agent | Fallback |
|---|---|---|---|---|---|---|
| A | 20 | 0.675 | 0.062 (0.045, 0.133) | 41 (33, 70) | 0/40 | 0 |
| R | 20 | 0.750 | 0.140 (0.113, 0.243) | 95 (85, 153) | 40/40 | 0 |
| R2 | 20 | 0.700 | 0.205 (0.175, 0.357) | 139 (126, 226) | 40/40 | 0 |
| K | 20 | 0.700 | 0.117 (0.083, 0.215) | 104 (77, 153) | 5/40 | 0 |
| K0 | 20 | 0.675 | 0.117 (0.083, 0.215) | 104 (76, 154) | 5/40 | 0 |
| RK | 20 | 0.675 | 0.180 (0.152, 0.307) | 163 (120, 226) | 40/40 | 0 |
| E2 | 20 | 0.675 | 0.128 (0.089, 0.243) | 113 (76, 179) | 5/40 | 0 |
| FR | 20 | 0.675 | 0.117 (0.081, 0.217) | 94 (64, 143) | 40/40 | 0 |

## Primary contrasts (resolve rate; tasks are units)

| Contrast | Tasks | Mean diff | 95% CI | Sign-flip p | Holm p |
|---|---|---|---|---|---|
| K - A | 20 | 0.025 | [0.000, 0.075] | 1.000 | 1.000 |
| RK - R | 20 | -0.075 | [-0.150, 0.000] | 0.250 | 0.750 |
| FR - R | 20 | -0.075 | [-0.200, 0.000] | 0.500 | 1.000 |

## Secondary contrasts and ablations (estimates only)

| Contrast | Tasks | Resolve diff [95% CI] | Cost diff $ [95% CI] | Time diff s [95% CI] |
|---|---|---|---|---|
| R - A | 20 | 0.075 [0.000, 0.200] | 0.077 [0.059, 0.097] | 54 [42, 67] |
| R2 - R | 20 | -0.050 [-0.125, 0.000] | 0.065 [0.040, 0.096] | 44 [26, 65] |
| K - K0 | 20 | 0.025 [0.000, 0.075] | -0.000 [-0.003, 0.004] | -0 [-2, 2] |
| K - R | 20 | -0.050 [-0.125, 0.000] | -0.023 [-0.046, -0.000] | 9 [-17, 43] |
| RK - A | 20 | 0.000 [-0.100, 0.125] | 0.117 [0.091, 0.144] | 122 [79, 178] |
| FR - A | 20 | 0.000 [0.000, 0.000] | 0.055 [0.040, 0.073] | 53 [31, 87] |
| E2 - A | 20 | 0.000 [0.000, 0.000] | 0.065 [0.040, 0.097] | 72 [41, 112] |
| E2 - R | 20 | -0.075 [-0.200, 0.000] | -0.012 [-0.044, 0.025] | 18 [-14, 57] |
| K0 - A | 20 | 0.000 [0.000, 0.000] | 0.054 [0.040, 0.070] | 63 [39, 99] |
| R2 - A | 20 | 0.025 [-0.100, 0.175] | 0.143 [0.115, 0.174] | 98 [80, 119] |

## Evidence quality against graded first submissions

| Signal | On wrong first submissions | On correct first submissions |
|---|---|---|
| Critic objects (K, K0) | 1/13 | 4/27 |
| Verified failing probe (E2, F) | 0/13 | 5/27 |
| Existing-test regression (X) | 0/13 | 0/27 |

Critic's failing probes after re-running on clean clones: {'code_failure': 13, 'env': 18, 'ambiguous': 10, 'broken_probe': 15, 'not_reproduced': 4}. Critic modified its clone's deliverable in 1/40 reviews (its verdict then judged a changed patch; the agent's patch was never touched). Evidence errors: 0.
Critic cost per review $0.050, time 60 s; verification 2 s; differential tests 13 s.

## Returns to the agent against checkpoint labels (runs)

| Config | Returned | Helpful (wrong to right) | Harmful (right to wrong) | Neutral |
|---|---|---|---|---|
| R | 40 | 3 | 0 | 37 |
| R2 | 40 | 3 | 2 | 35 |
| K | 5 | 1 | 0 | 4 |
| K0 | 5 | 0 | 0 | 5 |
| RK | 40 | 2 | 2 | 36 |
| E2 | 5 | 0 | 0 | 5 |
| FR | 40 | 0 | 0 | 40 |

## Boundary condition: difficulty (<15 min fix versus harder)

- easy (8 tasks): A 0.875, R 0.875, R2 0.875, K 0.875, K0 0.875, RK 0.875, E2 0.875, FR 0.875; K-A 0.000, RK-R 0.000, FR-R 0.000
- harder (12 tasks): A 0.542, R 0.667, R2 0.583, K 0.583, K0 0.542, RK 0.542, E2 0.542, FR 0.542; K-A 0.042, RK-R -0.125, FR-R -0.125
