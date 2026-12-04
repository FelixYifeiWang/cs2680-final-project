# v4 dev: the same judgment from decision models, an LLM and fixed rules

Phases: speed-ready-dev. Calls 360. Each call is one observation; a failed answer counts as wrong. 95% task-clustered bootstrap intervals. Latency excludes calls that needed a retry.

## submit-readiness: 30 items (20 yes), 15 tasks

| Judge | Calls | Failed | τ | Balanced accuracy [CI] | AUROC [CI] | Brier | Cost per call | Latency median / p95 (s) | Round 1 median | Later rounds median | Cached input |
|---|---|---|---|---|---|---|---|---|---|---|---|
| jev | 90 | 0 | 0.45 | 0.658 [0.450, 0.842] | 0.614 [0.326, 0.856] | 0.285 | $0.00008 | 0.06 / 0.08 | 0.06 | 0.06 | 0% |
| oai | 90 | 0 | 0.30 | 0.800 [0.600, 0.957] | 0.685 [0.360, 0.952] | 0.274 | $0.00009 | 0.14 / 0.30 | 0.13 | 0.15 | 46% |
| llm-none | 90 | 0 | 0.75 | 0.700 [0.467, 0.892] | 0.651 [0.333, 0.901] | 0.236 | $0.00085 | 0.59 / 0.88 | 0.59 | 0.59 | 33% |
| llm-med | 90 | 8 | 0.30 | 0.625 [0.440, 0.817] | 0.691 [0.378, 0.961] | 0.191 | $0.00848 | 10.81 / 27.01 | 11.53 | 9.56 | 31% |

Reference LLM: `llm-none`. Differences in balanced accuracy against it (margin −0.05):

- jev − llm-none: -0.042 [-0.175, +0.120]: not established
- oai − llm-none: +0.100 [-0.017, +0.292]: no worse (lower bound above the margin)
- llm-med − llm-none: -0.075 [-0.306, +0.142]: not established

