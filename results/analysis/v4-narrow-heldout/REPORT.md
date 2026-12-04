# v4 heldout: the same judgment from decision models, an LLM and fixed rules

Phases: speed-narrow-heldout. Calls 4016. Each call is one observation; a failed answer counts as wrong. 95% task-clustered bootstrap intervals. Latency excludes calls that needed a retry.

## J1 tests ran: 232 items (20 yes), 40 tasks

| Judge | Calls | Failed | τ | Balanced accuracy [CI] | AUROC [CI] | Brier | Cost per call | Latency median / p95 (s) | Round 1 median | Later rounds median | Cached input |
|---|---|---|---|---|---|---|---|---|---|---|---|
| jev | 464 | 0 | 0.60 | 0.963 [0.900, 1.000] | 1.000 [1.000, 1.000] | 0.007 | $0.00003 | 0.05 / 0.09 | 0.05 | 0.05 | 0% |
| oai | 464 | 0 | 0.60 | 0.975 [0.906, 1.000] | 1.000 [1.000, 1.000] | 0.001 | $0.00005 | 0.13 / 0.23 | 0.14 | 0.13 | 10% |
| llm-none | 464 | 0 | 0.50 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.000 | $0.00038 | 0.58 / 0.83 | 0.57 | 0.59 | 5% |
| llm-med | 464 | 0 | 0.90 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] | 0.000 | $0.00060 | 0.87 / 1.29 | 0.87 | 0.87 | 4% |
| rule | 232 items | 0 | — | 0.898 [0.762, 1.000] | — | — | $0 | ~0 | — | — | — |

Reference LLM: `llm-med`. Differences in balanced accuracy against it (margin −0.05):

- jev − llm-med: -0.037 [-0.100, +0.000]: not established
- oai − llm-med: -0.025 [-0.094, +0.000]: not established
- rule − llm-med: -0.102 [-0.238, +0.000]: not established
- llm-none − llm-med: +0.000 [+0.000, +0.000]: no worse (lower bound above the margin)

## J2 changed code reached: 38 items (1 yes), 25 tasks

| Judge | Calls | Failed | τ | Balanced accuracy [CI] | AUROC [CI] | Brier | Cost per call | Latency median / p95 (s) | Round 1 median | Later rounds median | Cached input |
|---|---|---|---|---|---|---|---|---|---|---|---|
| jev | 76 | 0 | 0.25 | 0.291 [0.217, 0.365] | 0.341 [0.199, 0.503] | 0.094 | $0.00003 | 0.06 / 0.10 | 0.06 | 0.05 | 0% |
| oai | 76 | 0 | 0.60 | 0.459 [0.414, 0.500] | 0.662 [0.500, 0.820] | 0.116 | $0.00006 | 0.13 / 0.22 | 0.13 | 0.13 | 9% |
| llm-none | 76 | 0 | 0.80 | 0.392 [0.314, 0.458] | 0.760 [0.606, 0.892] | 0.224 | $0.00045 | 0.61 / 1.04 | 0.61 | 0.60 | 7% |
| llm-med | 76 | 0 | 0.50 | 0.966 [0.923, 1.000] | 0.932 [0.846, 1.000] | 0.066 | $0.00111 | 1.39 / 2.85 | 1.28 | 1.49 | 0% |
| rule | 38 items | 0 | — | 0.473 [0.432, 0.500] | — | — | $0 | ~0 | — | — | — |

Reference LLM: `llm-med`. Differences in balanced accuracy against it (margin −0.05):

- jev − llm-med: -0.676 [-0.743, -0.608]: worse (upper bound below the margin)
- oai − llm-med: -0.507 [-0.538, -0.481]: worse (upper bound below the margin)
- rule − llm-med: -0.493 [-0.500, -0.479]: worse (upper bound below the margin)
- llm-none − llm-med: -0.574 [-0.639, -0.519]: worse (upper bound below the margin)

## J3 output incomplete: 232 items (1 yes), 40 tasks

| Judge | Calls | Failed | τ | Balanced accuracy [CI] | AUROC [CI] | Brier | Cost per call | Latency median / p95 (s) | Round 1 median | Later rounds median | Cached input |
|---|---|---|---|---|---|---|---|---|---|---|---|
| jev | 464 | 0 | 0.65 | 0.500 [0.500, 0.500] | 0.913 [0.871, 0.949] | 0.018 | $0.00003 | 0.05 / 0.09 | 0.05 | 0.05 | 0% |
| oai | 464 | 0 | 0.95 | 0.500 [0.500, 0.500] | 0.991 [0.978, 1.000] | 0.005 | $0.00005 | 0.13 / 0.25 | 0.13 | 0.13 | 9% |
| llm-none | 464 | 0 | 0.50 | 0.750 [0.750, 0.750] | 0.682 [0.672, 0.693] | 0.002 | $0.00039 | 0.58 / 0.88 | 0.55 | 0.60 | 2% |
| llm-med | 464 | 0 | 0.80 | 0.748 [0.743, 0.750] | 0.993 [0.986, 0.998] | 0.005 | $0.00064 | 0.91 / 1.90 | 0.90 | 0.92 | 5% |
| rule | 232 items | 0 | — | 1.000 [1.000, 1.000] | — | — | $0 | ~0 | — | — | — |

Reference LLM: `llm-med`. Differences in balanced accuracy against it (margin −0.05):

- jev − llm-med: -0.248 [-0.250, -0.243]: worse (upper bound below the margin)
- oai − llm-med: -0.248 [-0.250, -0.243]: worse (upper bound below the margin)
- rule − llm-med: +0.252 [+0.250, +0.257]: no worse (lower bound above the margin)
- llm-none − llm-med: +0.002 [+0.000, +0.007]: no worse (lower bound above the margin)

