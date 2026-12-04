# Analysis: dev2 (dev2)

Runs 200; tasks 10; ungraded 0; branch errors 0.

| Config | Tasks | Resolve rate | Policy cost $/run (median, p90) | Policy time s/run (median, p90) | Returned to agent | Fallback |
|---|---|---|---|---|---|---|
| A | 10 | 0.500 | 0.086 (0.077, 0.136) | 57 (58, 86) | 0/20 | 0 |
| R | 10 | 0.600 | 0.174 (0.163, 0.272) | 120 (120, 188) | 20/20 | 0 |
| R2 | 10 | 0.600 | 0.287 (0.234, 0.429) | 205 (165, 277) | 20/20 | 1 |
| K | 10 | 0.500 | 0.163 (0.122, 0.282) | 160 (108, 267) | 5/20 | 0 |
| K0 | 10 | 0.550 | 0.144 (0.121, 0.238) | 145 (108, 226) | 5/20 | 0 |
| RK | 10 | 0.550 | 0.198 (0.183, 0.255) | 185 (149, 224) | 20/20 | 0 |
| E2 | 10 | 0.500 | 0.147 (0.119, 0.224) | 151 (107, 265) | 2/20 | 0 |
| X | 10 | 0.500 | 0.092 (0.095, 0.136) | 66 (70, 91) | 3/20 | 0 |
| F | 10 | 0.500 | 0.155 (0.119, 0.235) | 155 (107, 328) | 2/20 | 0 |
| FR | 10 | 0.600 | 0.172 (0.145, 0.312) | 145 (121, 205) | 20/20 | 0 |

## Primary contrasts (resolve rate; tasks are units)

| Contrast | Tasks | Mean diff | 95% CI | Sign-flip p | Holm p |
|---|---|---|---|---|---|
| E2 - A | 10 | 0.000 | [0.000, 0.000] | 1.000 | 1.000 |
| E2 - R | 10 | -0.100 | [-0.250, 0.000] | 0.500 | 1.000 |
| K - R | 10 | -0.100 | [-0.300, 0.000] | 1.000 | 1.000 |

## Secondary contrasts and ablations (estimates only)

| Contrast | Tasks | Resolve diff [95% CI] | Cost diff $ [95% CI] | Time diff s [95% CI] |
|---|---|---|---|---|
| R - A | 10 | 0.100 [0.000, 0.250] | 0.088 [0.071, 0.109] | 62 [50, 75] |
| K - A | 10 | 0.000 [-0.150, 0.150] | 0.077 [0.039, 0.126] | 103 [50, 172] |
| K0 - A | 10 | 0.050 [0.000, 0.150] | 0.058 [0.039, 0.082] | 88 [45, 155] |
| X - A | 10 | 0.000 [0.000, 0.000] | 0.006 [0.000, 0.014] | 9 [4, 17] |
| F - A | 10 | 0.000 [0.000, 0.000] | 0.069 [0.033, 0.131] | 97 [42, 174] |
| K - K0 | 10 | -0.050 [-0.150, 0.000] | 0.019 [0.000, 0.044] | 15 [0, 33] |
| E2 - K | 10 | 0.000 [-0.150, 0.150] | -0.016 [-0.051, 0.010] | -9 [-32, 8] |
| F - E2 | 10 | 0.000 [0.000, 0.000] | 0.008 [0.000, 0.024] | 4 [0, 11] |
| F - R | 10 | -0.100 [-0.250, 0.000] | -0.019 [-0.054, 0.032] | 35 [-21, 113] |
| X - R | 10 | -0.100 [-0.250, 0.000] | -0.083 [-0.100, -0.068] | -53 [-62, -45] |

## Evidence quality against graded first submissions

| Signal | On wrong first submissions | On correct first submissions |
|---|---|---|
| Critic objects (K, K0) | 4/10 | 1/10 |
| Verified failing probe (E2, F) | 2/10 | 0/10 |
| Existing-test regression (X) | 2/10 | 1/10 |

Critic's failing probes after re-running on clean clones: {'env': 28, 'ambiguous': 4, 'not_reproduced': 5, 'broken_probe': 5, 'code_failure': 2}. Critic modified its clone's deliverable in 0/20 reviews (its verdict then judged a changed patch; the agent's patch was never touched). Evidence errors: 0.
Critic cost per review $0.047, time 80 s; verification 3 s; differential tests 4 s.

## Returns to the agent against checkpoint labels (runs)

| Config | Returned | Helpful (wrong to right) | Harmful (right to wrong) | Neutral |
|---|---|---|---|---|
| R | 20 | 2 | 0 | 18 |
| R2 | 20 | 2 | 0 | 18 |
| K | 5 | 1 | 1 | 3 |
| K0 | 5 | 1 | 0 | 4 |
| RK | 20 | 1 | 0 | 19 |
| E2 | 2 | 0 | 0 | 2 |
| X | 3 | 0 | 0 | 3 |
| F | 2 | 0 | 0 | 2 |
| FR | 20 | 2 | 0 | 18 |

## Boundary condition: difficulty (<15 min fix versus harder)

- easy (2 tasks): A 1.000, R 1.000, R2 1.000, K 1.000, K0 1.000, RK 1.000, E2 1.000, X 1.000, F 1.000, FR 1.000; E2-A 0.000, E2-R 0.000, K-R 0.000
- harder (8 tasks): A 0.375, R 0.500, R2 0.500, K 0.375, K0 0.438, RK 0.438, E2 0.375, X 0.375, F 0.375, FR 0.500; E2-A 0.000, E2-R -0.125, K-R -0.125
