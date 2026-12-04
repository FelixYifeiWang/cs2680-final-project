# v5 results: v5-dev-read

152 runs; 0 not yet graded. Tasks are the units; quality margin δ = 0.05.

## Per arm

| Arm | Runs | Graded | Solve rate | Mean cost | Mean runtime (s) | Median runtime (s) | Calls | High share | Decision cost | Hung calls | Decision errors | Reads expanded |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M | 38 | 38 | 0.711 | $0.0748 | 64.4 | 34.8 | 15.8 | 0.00 | $0.0000 | 0 | 0 | 0/0 |
| RX | 38 | 38 | 0.658 | $0.0719 | 62.6 | 36.5 | 14.8 | 0.00 | $0.0000 | 0 | 0 | 12/38 |
| JX | 38 | 38 | 0.684 | $0.0792 | 71.0 | 41.2 | 16.2 | 0.00 | $0.0025 | 1 | 0 | 39/40 |
| OX | 38 | 38 | 0.684 | $0.0832 | 70.0 | 40.6 | 16.3 | 0.00 | $0.0054 | 1 | 0 | 30/42 |

## Paired comparisons (a vs b)

Solve-rate diff = a − b (mean over tasks). Ratios are a / b of task-mean totals.

| Comparison | Tasks | Solve-rate diff [95% CI] | p | Task wins/losses | Cost ratio [95% CI] | Runtime ratio [95% CI] |
|---|---|---|---|---|---|---|
| RX vs M | 38 | -0.053 [-0.158, +0.053] | 0.624 | 1/3 | 0.96 [0.81, 1.13] | 0.97 [0.81, 1.15] |
| JX vs M | 38 | -0.026 [-0.132, +0.079] | 1.000 | 2/3 | 1.06 [0.87, 1.28] | 1.10 [0.87, 1.42] |
| OX vs M | 38 | -0.026 [-0.079, +0.000] | 1.000 | 0/1 | 1.11 [0.89, 1.39] | 1.09 [0.79, 1.50] |
| JX vs RX | 38 | +0.026 [-0.079, +0.132] | 1.000 | 3/2 | 1.10 [0.92, 1.31] | 1.13 [0.92, 1.45] |
| OX vs RX | 38 | +0.026 [-0.079, +0.132] | 1.000 | 3/2 | 1.16 [0.91, 1.46] | 1.12 [0.81, 1.52] |

## Pre-registered criteria (DURING5.md)

Read on fresh tasks only; on dev they are screening numbers.

| Arm | (a) no worse than H, cheaper and faster | (b) better than L, cheaper than H | Solve-rate p vs H (Holm) | Solve-rate p vs L (Holm) |
|---|---|---|---|---|

| Comparison | Passes the decision-model bar | Solve-rate p (Holm) |
|---|---|---|
