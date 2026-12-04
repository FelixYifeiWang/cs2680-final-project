# v4 end-to-end: how often each judgment arises, and what a call adds to a run

110 first-submission runs (v1 dev, v1 held-out, dev2, eval2), counted up to the first submission.

| Per run | Mean | Median |
|---|---|---|
| Readiness occasions (submissions) | 1 | 1 |
| Python-running commands (J1, J3 occasions) | 6.4 | 5.0 |
| Failing Python-running commands (J2 occasions) | 0.9 | 0.0 |
| Truncated outputs shown to the agent | 0.7 | 0.0 |
| Agent model calls | 15.2 | 12.0 |
| Agent active time (s) | 59.1 | 32.9 |

Median agent model latency per call: 2.27 s.

| Judge | Readiness, once per run: s (% of median active time) | J1 on every Python command: s per run (%) |
|---|---|---|
| jev | 0.06 (0.2%) | 0.3 (1.0%) |
| oai | 0.14 (0.4%) | 0.8 (2.6%) |
| llm-none | 0.59 (1.8%) | 3.7 (11.2%) |
| llm-med | 10.81 (32.9%) | 5.5 (16.9%) |
