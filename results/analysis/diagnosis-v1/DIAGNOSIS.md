# Diagnosis of the frozen v1 experiment (heldout)

Units: 40; first-submission (checkpoint) correct: 26/40 (65%).

## 1. Did D choose differently from C?

| Source | Provider | Multi-option decisions | D differs from C's rule |
|---|---|---|---|
| live gates | jev | 54 | 19/54 (35%) |
| live gates | oai | 53 | 10/53 (19%) |
| replay (modal of 5) | jev | 40 | 16/40 (40%) |
| replay (modal of 5) | oai | 40 | 7/40 (18%) |

Rule picks: {'existing_tests': 38, 'patch_static': 2}. D picks: jev {'existing_tests': 24, 'repro_rerun': 16}, oai {'existing_tests': 33, 'repro_rerun': 7}.

## 2. Did checks produce new evidence about correctness?

Every available check ran once on each saved first-submission state (replay). Outcome classes come from exit codes and output text.

| Check | Available | On correct patches: pass / code-failure / env-broken / timeout | On wrong patches: pass / code-failure / env-broken / timeout |
|---|---|---|---|
| existing_tests | 38/40 | 19 / 5 / 0 / 0 | 11 / 2 / 0 / 1 |
| repro_rerun | 40/40 | 25 / 1 / 0 / 0 | 14 / 0 / 0 / 0 |
| patch_static | 40/40 | 26 / 0 / 0 / 0 | 14 / 0 / 0 / 0 |

Wrong first submissions with at least one check reporting a code failure: 2/14 (14%). Correct first submissions with one: 6/26 (23%).

## 3. Did the judges act on check results?

Mean change in P(ready) from adding a check's output to the packet (replay, mean of 5 calls), by the check's outcome class. A judge that reads the evidence should move up on passes and down on code failures.

| Provider | Check | pass: dP (n) | code failure: dP (n) | env/broken: dP (n) |
|---|---|---|---|---|
| jev | existing_tests | +0.14 (30) | -0.26 (7) | n/a (0) |
| jev | repro_rerun | +0.04 (39) | -0.10 (1) | n/a (0) |
| jev | patch_static | +0.05 (40) | n/a (0) | n/a (0) |
| oai | existing_tests | +0.13 (30) | +0.02 (7) | n/a (0) |
| oai | repro_rerun | +0.03 (39) | -0.01 (1) | n/a (0) |
| oai | patch_static | +0.07 (40) | n/a (0) | n/a (0) |

## 4. Were continues on wrong patches repaired?

| Config | Wrong first submissions | Continued on them | Repaired (final correct) | Continued on correct ones | Broke a correct one |
|---|---|---|---|---|---|
| R | 14 | 14/14 (100%) | 3/14 (21%) | 26/26 (100%) | 0 |
| B-jev | 14 | 7/14 (50%) | 2/7 (29%) | 9/26 (35%) | 0 |
| B-oai | 14 | 8/14 (57%) | 1/8 (12%) | 11/26 (42%) | 0 |
| C-jev | 14 | 8/14 (57%) | 0/8 (0%) | 7/26 (27%) | 0 |
| C-oai | 14 | 6/14 (43%) | 1/6 (17%) | 7/26 (27%) | 0 |
| D-jev | 14 | 7/14 (50%) | 1/7 (14%) | 7/26 (27%) | 0 |
| D-oai | 14 | 7/14 (50%) | 0/7 (0%) | 6/26 (23%) | 0 |

Wrong first submissions fixed by at least one configuration: 3/14 (21%): django__django-14787__r2 (B-jev/D-jev/R), scikit-learn__scikit-learn-13142__r2 (R), sympy__sympy-19040__r2 (B-jev/B-oai/C-oai/R)

## 5. Where did the C and D gates lose each wrong first submission?

Gate 1 on units whose first submission was wrong. Ineffective check: the chosen check did not report a code failure and the judge submitted. Poor decision: the check reported a code failure but the judge submitted. Failed repair: the judge continued but the final patch was still wrong.

| Config | Wrong units | Ineffective check | Poor decision | Continued anyway (no failure seen) | Failed repair | Fixed |
|---|---|---|---|---|---|---|
| C-jev | 14 | 6 | 0 | 6 | 8 | 0 |
| C-oai | 14 | 6 | 2 | 5 | 5 | 1 |
| D-jev | 14 | 7 | 0 | 6 | 6 | 1 |
| D-oai | 14 | 5 | 2 | 7 | 7 | 0 |

