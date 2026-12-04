# Analysis: smoke

Runs: 8; tasks: 1; ungraded runs: 0; branch errors: 0.

## Per configuration (task-level means; tasks are the units)

| Config | Tasks | Resolve rate | Cost $/run (median, p90) | Time s/run (median, p90) | Continued | Fallback |
|---|---|---|---|---|---|---|
| A | 1 | 1.000 | 0.032 (0.032, 0.032) | 28 (28, 28) | 0/1 | 0 |
| R | 1 | 1.000 | 0.057 (0.057, 0.057) | 46 (46, 46) | 1/1 | 0 |
| B-jev | 1 | 1.000 | 0.157 (0.157, 0.157) | 113 (113, 113) | 1/1 | 0 |
| B-oai | 1 | 1.000 | 0.032 (0.032, 0.032) | 28 (28, 28) | 0/1 | 0 |
| C-jev | 1 | 1.000 | 0.032 (0.032, 0.032) | 32 (32, 32) | 0/1 | 0 |
| C-oai | 1 | 1.000 | 0.032 (0.032, 0.032) | 32 (32, 32) | 0/1 | 0 |
| D-jev | 1 | 1.000 | 0.032 (0.032, 0.032) | 32 (32, 32) | 0/1 | 0 |
| D-oai | 1 | 1.000 | 0.032 (0.032, 0.032) | 33 (33, 33) | 0/1 | 0 |

## Primary: D - C resolve rate, per provider

| Contrast | Tasks | Mean diff | 95% CI (task bootstrap) | Sign-flip p | Holm p |
|---|---|---|---|---|---|
| D-jev - C-jev | 1 | 0.000 | [0.000, 0.000] | 1.000 | 1.000 |
| D-oai - C-oai | 1 | 0.000 | [0.000, 0.000] | 1.000 | 1.000 |

Cross-provider difference (D-C)jev - (D-C)oai: 0.000 [0.000, 0.000] over 1 tasks (estimate only).

## Secondary contrasts (estimates; no significance claims)

| Contrast | Tasks | Resolve diff [95% CI] | Cost diff $ [95% CI] | Time diff s [95% CI] |
|---|---|---|---|---|
| B-jev - A | 1 | 0.000 [0.000, 0.000] | 0.125 [0.125, 0.125] | 85 [85, 85] |
| B-oai - A | 1 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0 [0, 0] |
| C-jev - B-jev | 1 | 0.000 [0.000, 0.000] | -0.125 [-0.125, -0.125] | -81 [-81, -81] |
| C-oai - B-oai | 1 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 4 [4, 4] |
| D-jev - B-jev | 1 | 0.000 [0.000, 0.000] | -0.125 [-0.125, -0.125] | -81 [-81, -81] |
| D-oai - B-oai | 1 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 5 [5, 5] |
| R - A | 1 | 0.000 [0.000, 0.000] | 0.025 [0.025, 0.025] | 18 [18, 18] |
| B-jev - R | 1 | 0.000 [0.000, 0.000] | 0.100 [0.100, 0.100] | 67 [67, 67] |
| B-oai - R | 1 | 0.000 [0.000, 0.000] | -0.025 [-0.025, -0.025] | -18 [-18, -18] |
| C-jev - R | 1 | 0.000 [0.000, 0.000] | -0.025 [-0.025, -0.025] | -14 [-14, -14] |
| C-oai - R | 1 | 0.000 [0.000, 0.000] | -0.025 [-0.025, -0.025] | -14 [-14, -14] |
| D-jev - R | 1 | 0.000 [0.000, 0.000] | -0.025 [-0.025, -0.025] | -14 [-14, -14] |
| D-oai - R | 1 | 0.000 [0.000, 0.000] | -0.025 [-0.025, -0.025] | -13 [-13, -13] |

## Continues against checkpoint labels (runs)

| Config | Continued | Helpful (wrong to right) | Harmful (right to wrong) | Neutral |
|---|---|---|---|---|
| R | 1 | 0 | 0 | 1 |
| B-jev | 1 | 0 | 0 | 1 |
| B-oai | 0 | 0 | 0 | 0 |
| C-jev | 0 | 0 | 0 | 0 |
| C-oai | 0 | 0 | 0 | 0 |
| D-jev | 0 | 0 | 0 | 0 |
| D-oai | 0 | 0 | 0 | 0 |

Boundary, tests run after the last edit = True: D-jev - C-jev n/a (0 tasks); D-oai - C-oai n/a (0 tasks) (estimate only).

Boundary, tests run after the last edit = False: D-jev - C-jev 0.000 (1 tasks); D-oai - C-oai 0.000 (1 tasks) (estimate only).

## Replay on identical saved states (decision level; research only)

| Provider | Arm | States | Accuracy at tau (task mean) | AUROC of P(ready) [95% CI, task-clustered] | Regret vs best check |
|---|---|---|---|---|---|
| jev | B | 1 | 0.000 | n/a [n/a, n/a] |  |
| jev | C | 1 | 1.000 | n/a [n/a, n/a] | 0.000 |
| jev | D | 1 | 1.000 | n/a [n/a, n/a] | 0.000 |

jev: replay D - C decision accuracy 0.000 [0.000, 0.000], sign-flip p 1.000 over 1 tasks.
| oai | B | 1 | 1.000 | n/a [n/a, n/a] |  |
| oai | C | 1 | 1.000 | n/a [n/a, n/a] | 0.000 |
| oai | D | 1 | 1.000 | n/a [n/a, n/a] | 0.000 |

oai: replay D - C decision accuracy 0.000 [0.000, 0.000], sign-flip p 1.000 over 1 tasks.
