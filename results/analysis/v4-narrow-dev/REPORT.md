# v4 dev: the same judgment from decision models, an LLM and fixed rules

Phases: speed-narrow-dev. Calls 2928. Each call is one observation; a failed answer counts as wrong. 95% task-clustered bootstrap intervals. Latency excludes calls that needed a retry.

## J1 tests ran: 112 items (9 yes), 15 tasks

| Judge | Calls | Failed | τ | Balanced accuracy [CI] | AUROC [CI] | Brier | Cost per call | Latency median / p95 (s) | Round 1 median | Later rounds median | Cached input |
|---|---|---|---|---|---|---|---|---|---|---|---|
| jev | 336 | 0 | 0.60 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.012 | $0.00004 | 0.05 / 0.09 | 0.05 | 0.05 | 0% |
| oai | 336 | 0 | 0.60 | 0.990 [0.968, 1.000] | 0.988 [0.957, 1.000] | 0.021 | $0.00005 | 0.14 / 0.29 | 0.14 | 0.14 | 27% |
| llm-none | 336 | 0 | 0.50 | 0.985 [0.953, 1.000] | 0.996 [0.991, 1.000] | 0.026 | $0.00042 | 0.61 / 0.89 | 0.61 | 0.60 | 21% |
| llm-med | 336 | 0 | 0.90 | 0.995 [0.984, 1.000] | 1.000 [1.000, 1.000] | 0.011 | $0.00069 | 0.91 / 1.65 | 0.90 | 0.91 | 16% |
| rule | 112 items | 0 | — | 0.944 [0.786, 1.000] | — | — | $0 | ~0 | — | — | — |

Reference LLM: `llm-med`. Differences in balanced accuracy against it (margin −0.05):

- jev − llm-med: +0.005 [+0.000, +0.016]: no worse (lower bound above the margin)
- oai − llm-med: -0.005 [-0.016, +0.000]: no worse (lower bound above the margin)
- rule − llm-med: -0.051 [-0.214, +0.014]: not established
- llm-none − llm-med: -0.010 [-0.032, +0.000]: no worse (lower bound above the margin)

## J2 changed code reached: 20 items (3 yes), 9 tasks

| Judge | Calls | Failed | τ | Balanced accuracy [CI] | AUROC [CI] | Brier | Cost per call | Latency median / p95 (s) | Round 1 median | Later rounds median | Cached input |
|---|---|---|---|---|---|---|---|---|---|---|---|
| jev | 60 | 0 | 0.25 | 0.882 [0.811, 0.967] | 0.924 [0.813, 1.000] | 0.092 | $0.00003 | 0.05 / 0.08 | 0.05 | 0.05 | 0% |
| oai | 60 | 0 | 0.60 | 0.971 [0.938, 1.000] | 0.961 [0.915, 1.000] | 0.089 | $0.00006 | 0.13 / 0.23 | 0.13 | 0.13 | 16% |
| llm-none | 60 | 0 | 0.80 | 0.755 [0.413, 1.000] | 0.857 [0.617, 1.000] | 0.182 | $0.00048 | 0.63 / 0.94 | 0.63 | 0.63 | 0% |
| llm-med | 60 | 0 | 0.50 | 0.990 [0.979, 1.000] | 0.989 [0.972, 1.000] | 0.017 | $0.00152 | 1.59 / 4.18 | 1.53 | 1.59 | 6% |
| rule | 20 items | 0 | — | 0.745 [0.402, 1.000] | — | — | $0 | ~0 | — | — | — |

Reference LLM: `llm-med`. Differences in balanced accuracy against it (margin −0.05):

- jev − llm-med: -0.108 [-0.183, -0.033]: not established
- oai − llm-med: -0.020 [-0.042, +0.000]: no worse (lower bound above the margin)
- rule − llm-med: -0.245 [-0.587, +0.000]: not established
- llm-none − llm-med: -0.235 [-0.576, +0.000]: not established

## J3 output incomplete: 112 items (3 yes), 15 tasks

| Judge | Calls | Failed | τ | Balanced accuracy [CI] | AUROC [CI] | Brier | Cost per call | Latency median / p95 (s) | Round 1 median | Later rounds median | Cached input |
|---|---|---|---|---|---|---|---|---|---|---|---|
| jev | 336 | 0 | 0.65 | 0.995 [0.985, 1.000] | 0.997 [0.988, 1.000] | 0.031 | $0.00004 | 0.05 / 0.09 | 0.05 | 0.05 | 0% |
| oai | 336 | 0 | 0.95 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.009 | $0.00005 | 0.14 / 0.29 | 0.13 | 0.14 | 31% |
| llm-none | 336 | 0 | 0.50 | 0.881 [0.820, 0.997] | 0.991 [0.982, 0.999] | 0.020 | $0.00044 | 0.60 / 0.91 | 0.59 | 0.60 | 17% |
| llm-med | 336 | 0 | 0.80 | 0.989 [0.978, 0.998] | 0.995 [0.988, 1.000] | 0.022 | $0.00073 | 0.95 / 2.15 | 0.97 | 0.94 | 18% |
| rule | 112 items | 0 | — | 1.000 [1.000, 1.000] | — | — | $0 | ~0 | — | — | — |

Reference LLM: `llm-med`. Differences in balanced accuracy against it (margin −0.05):

- jev − llm-med: +0.006 [+0.001, +0.014]: no worse (lower bound above the margin)
- oai − llm-med: +0.011 [+0.002, +0.022]: no worse (lower bound above the margin)
- rule − llm-med: +0.011 [+0.002, +0.022]: no worse (lower bound above the margin)
- llm-none − llm-med: -0.108 [-0.167, +0.006]: not established

