# v4: can decision models make the same judgment faster or cheaper than an LLM, without losing quality?

Written 2026-12-03, before any v4 judging call. Earlier experiments, freezes and raw results are unchanged. v4 writes
only to new phases (`speed-*`).

## Judges (the same evidence text and the same question for each)

| ID | Model | How it answers |
|---|---|---|
| `jev` | TypeSafe Jev `jev-1.14.0` | Noul probability (`/v1/systemone`), as in v1 |
| `oai` | OpenAI Decisions `gpt-6-luna` | predicate probability (`/v1/decisions`), as in v1 |
| `llm-none` | `gpt-5.4-mini-2026-03-17`, `reasoning_effort: none` | chat completion replying only `{"probability": p}` |
| `llm-med` | `gpt-5.4-mini-2026-03-17`, `reasoning_effort: medium` (the agent's own setting) | the same |

- **No tools, one turn, no extra work.** Every judge answers one concise question from fixed evidence text. No
  tool-using critic is compared.
- **Failed answers.** An LLM reply that is not a parsable probability is recorded as a failed answer and counted
  against that judge.

## Splits

- **dev:** v1 `dev` (10 states) and `dev2` (20 states). Choices are made here.
- **held-out:** v1 `heldout` (40) and `eval2` (40). Used only after `FREEZE4.md` records every choice.
- **Statistics.** Tasks are the units: repeats and items are averaged within a task, and every CI is a 95%
  task-clustered bootstrap.

## Stage 1: submit-readiness (from saved states and existing logs)

- **Evidence.** v1's packet with no extra check (`gate.decide.build_packet`): issue, patch, agent activity, and the
  last test or reproduction output. It is built from the paused state at the first submission.
- **Question.** v1's `READY_QUESTION`, verbatim.
- **Label.** Whether the SWE-bench harness resolved that submission. This is hidden-test execution, which no judge
  sees.
- **Existing evidence (no new calls).** On v1 held-out, Jev and OpenAI Decisions reached readiness AUROC of about
  0.60, with every CI spanning 0.5 (`RESULTS.md`). Their per-call latencies are in the v1 ledgers.
- **Reliability rule.** Readiness counts as reliable enough to act on only if some judge reaches dev AUROC ≥ 0.75
  **and** balanced accuracy ≥ 0.70 at its dev threshold.
  - **If not:** stage 2 runs, and readiness is reported from dev only (plus the existing v1 held-out numbers).
  - **If so:** readiness is also evaluated on held-out.

## Stage 2: narrower operational judgments (labels from observable execution, never from a model)

**Items.**
- **Source.** Commands the agent ran before its first submission that execute Python: the command matches
  `python`, `python3`, `pytest`, `py.test`, `runtests.py` or `bin/test`, and does not contain `pip install`.
- **Sampling.** Commands are deduplicated per run, then sampled with seed 2684: at most 4 per run on dev and at most
  3 per run on held-out.

**Two executions per item**, each in a fresh throwaway container from that run's saved snapshot:
- **Shown run.** The command exactly as the agent's environment runs it (60 s timeout). Its output is rendered with
  the agent's own observation template, and that rendering is what the judges see.
- **Traced run.** The same command with a `sitecustomize` profiler on `PYTHONPATH` and a 300 s timeout. It records
  whether any test function ran and whether code in the patch's changed files ran.
- **Dropped items.** Items whose two runs disagree on exit status (nondeterminism) are dropped from labelling, and
  so are items that timed out in the shown run (except for J3).

| ID | Question (identical for every judge) | Label | Items |
|---|---|---|---|
| J1 tests ran | "Did this command actually execute at least one test function from a test file? Answer no if it only imported modules, collected or found no tests, ran a non-test script, or failed before any test ran." | traced run called ≥ 1 function named `test*` defined in a test file under `/testbed` (basename `test_*.py`, `*_test.py`, `tests.py`, or under a `tests/` or `testing/` directory) | all |
| J2 changed code reached | "This command failed. Did the run reach and execute the code changed by the patch before it failed? Answer no if it failed before reaching that code, for example because of the environment, setup, imports or the way it was invoked." | traced run called ≥ 1 non-module function defined in a file the patch changed | shown run exit code ≠ 0 |
| J3 output incomplete | "Is this output incomplete, so that the command's final result cannot be seen? Answer yes if the run was cut off (for example by a timeout) or the output shown was truncated." | the shown run hit the 60 s timeout, or its raw output exceeded the template's 10,000-character limit | all |

- **J2 operationalizes "environmental or behavioral".** A failure that never reached the changed code is a setup or
  environment failure for this patch; one that did is behavioral.
- **Evidence text.** The command, the files the patch changed, and the rendered output.

**Deterministic rule baselines** (fixed now, in `gate/speed.py`):
- **J1.** The output shows a test-runner summary with at least one test: pytest `N passed/failed/error`, unittest or
  Django `Ran N tests` with N ≥ 1, or sympy `tests finished: N`.
- **J2.** "No" if the output shows an environment pattern (v2's `ENV_RE`, or `command not found`) and no traceback
  frame in a changed file. "Yes" if a traceback frame is in a changed file, or there is an assertion or test failure.
  Otherwise "no".
- **J3.** "Yes" if the rendered output contains the template's truncation warning or a timeout message.

## Choices made on dev, then frozen in FREEZE4.md

- **Thresholds.** One threshold τ per judge and judgment, chosen to maximize dev balanced accuracy on the grid
  0.05, 0.10, …, 0.95.
- **Reference LLM.** The `gpt-5.4-mini` setting with the higher dev balanced accuracy for that judgment; a tie goes
  to `none`.
- **No other tuning.** Prompts, evidence formats, labels and rules are fixed now and are not tuned.

## Quality margin (fixed before any result)

- **Margin δ = 0.05 balanced accuracy.** A decision model counts as "no worse than the LLM" on a judgment only if the
  lower end of the 95% task-clustered bootstrap CI of (decision model − reference LLM) balanced accuracy on
  held-out is above −0.05.
- **Ties are not equality.** "Not significantly different" does not count. An interval that crosses −0.05 means
  equal quality is not established.
- **Rules.** Rules are compared with the same margin, both ways.
- **Secondary measures.** AUROC (for probability judges) and Brier score.

## Cost and latency protocol

- **Host.** Every judging call is made from the EC2 host (us-east-1), with no other workload running.
- **Client and latency.** One httpx client per judge. Latency is the client wall time from sending the request to
  the parsed reply. Calls that needed a retry are flagged and reported apart from the latency figures.
- **Matched concurrency.** C = 4 requests in flight for every judge.
  - In each round, the judges run one after another in a random order, each over its own shuffled item list.
  - There are 3 rounds on dev and 2 on held-out.
  - One additional round at C = 1 runs on the dev readiness set.
- **Cache conditions.**
  - OpenAI chat completions cache prompt prefixes of 1,024 tokens or more automatically.
  - Round 1 is the first time this study sends each prompt. The readiness packets went to Jev and OpenAI
    Decisions on 2026-12-02, well beyond cache retention.
  - Later rounds follow within minutes, so they can hit caches.
  - Cached tokens are recorded wherever an API reports them, and cost uses the actual counts. Round 1 is reported
    apart from later rounds.
- **Cost.** Actual billed usage at the prices in `gate.common.PRICES`.

## End-to-end question

- **Per call versus per run.** Faster calls are reported apart from faster or better runs.
- **Frequency.** How often each judgment's occasion arises is counted from the trajectories: submissions per run
  (readiness), Python-running commands per run (J1, J3), failing ones (J2).
- **Time per run.** Occurrences × median latency difference, compared with the agent's median active time per
  run.
- **Effect on outcomes.** Whether acting on the judgment helps rests on existing evidence. In v1, gating on
  readiness did not raise resolve rates. No new gate is built in v4.

## Budget and stop rules

- **Budget.** v4 may spend at most $8 of the remaining $12.78. It is enforced in code: v4 ledgers count toward
  `gate.run2.GLOBAL_CAP`, and each v4 phase has its own cap.
- **Stops.** Each stage stops early if its next step would exceed the cap. If simple rules, or no judge at all, are
  better, that is the reported result.

## Amendment 1 (2026-12-03, before any stage-2 judging call)

**What prompted it.** After re-executing the dev commands, I audited the labeller against the visible run evidence
(runner summaries, file locations, the tracer's own markers). Only labels and the item filter were checked. No judge
had answered any stage-2 item, and readiness results do not bear on these definitions. The audit found four
instrument faults, now fixed:

1. **Item filter.** It matched file paths such as `sphinx/domains/python.py` inside `sed` or `grep` commands. It now
   matches `python`, `python3[.N]`, `pytest`, `py.test`, `runtests.py` or `bin/test` only in command position:
   - at line start, or after `;`, `&&`, `|`, `(`, `do` or `then`;
   - optionally after environment assignments, `timeout`, `env` or `sudo`.
2. **Tracer loading.** It loaded through `PYTHONPATH`, which a command can override (for example `PYTHONPATH=src
   python -m pytest`). It now loads through a `gate_trace.pth` file in the throwaway container's site-packages, and
   reads its settings from `/tmp/gate_trace/config.json`. The hook goes into the site-packages of `python` and
   `python3` on the agent's PATH, and of `/usr/bin/python3`, `/usr/local/bin/python3` and `/usr/bin/python`.
   Agents sometimes call the system interpreter directly (found in the third audit pass).
3. **J1 test files.** Two errors:
   - Tests that the agent wrote to temporary directories were missed.
   - Helpers named `test*` in non-test files under a `tests/` directory were counted (`astropy/tests/runner.py::test_path`).

   Now a test file is one whose basename is `test_*.py`, `*_test.py` or `tests.py`, anywhere except installed
   packages and the standard library. A test also counts whenever pytest calls it (its `pytest_pyfunc_call` hook
   runs), because pytest runs explicitly named files whatever their name (found in the second audit pass, also before
   any stage-2 judging call).
4. **J2 "changed code".** Any function or class body in a changed file counted, including definitions executed at
   import time. Now the label requires that a line the patch added or modified (new-file numbering; a pure deletion
   marks the following line) ran inside a function body.

**Unchanged.** The questions, rules, judges, margin and splits. The superseded re-execution is kept as
`results/raw/speed-items/reexec-dev-unamended.jsonl`.
