# Freeze v5 (before any fresh v5 run)

Frozen on 2026-12-04, after the dev screen and the read-more screen and before any fresh-task run. The protocol is
`DURING5.md` with amendments 1 to 4. The machine-readable choices are in `FREEZE5.json` (`3a0a582c46817d8e`).

## What runs on fresh tasks

- **Tasks.** fresh5 + fresh5b: 80 SWE-bench Verified tasks that no earlier phase selected. Each was drawn by seed from
  instance id, repository and difficulty only. Every task runs once in every arm.
- **Arms.** Six:
  - L, M and H: fixed low, medium and high thinking.
  - RS: the rule switch.
  - JS and OS: the Jev and OpenAI Decisions switches, both at τ = 0.5.
  - No read-more arm advanced.
- **Held fixed.**
  - Agent and model: mini-swe-agent 2.4.6, upstream `swebench.yaml`, `gpt-5.4-mini-2026-03-17`.
  - Limits: 250 steps, $1.00, 3600 s wall per run, 60 s per command, 180 s per model request.
  - Config hash: `bf0116f1ae75fdda`.
- **Queue.** All 480 (task, arm) jobs are shuffled together (seed 2682) and served by 8 workers. The runner starts no
  job once v5 spend passes $95.
- **Command.**
  `python -m gate.during batch --set fresh5,fresh5b --phase v5-fresh --arms L,M,H,RS,JS,OS --repeats 1 --workers 8`
- **Grading.** `python -m gate.evaluate --phase v5-fresh`, a separate process. Harness errors are graded once more;
  a patch that errors twice counts as unsolved.

## Primary comparisons and how each is read

The analysis is `analysis/v5_effort.py --phase v5-fresh`. It writes a criteria table computed by the tested
functions `benefit_a`, `benefit_b` and `decision_bar`.

| Question | Comparison | Passes when |
|---|---|---|
| (a) As good as high thinking, but cheaper and faster | RS, JS, OS vs H | Solve-rate lower bound > −0.05, and both the cost and the runtime ratio have upper bounds < 1 |
| (b) Better than low thinking, at less than high's cost | RS, JS, OS vs L | Solve-rate lower bound > 0, and the cost ratio vs H has an upper bound < 1 |
| Does a decision model add value over the rule | JS, OS vs RS | Wins on one metric (interval) and loses on none (diff < −0.05 or ratio > 1.10) |

- **Secondary estimates:** H vs L, M vs L, H vs M, and each switch vs M.
- **Holm.** Solve-rate p-values are Holm-adjusted over the 8 primary comparisons.
- **Reading.** A failed criterion is reported as "not established", never as "equal" or "worse". Tasks no run
  solved are "unsolved by these runs".

## Frozen files (SHA-256, first 16 hex digits)

| File | Hash |
|---|---|
| `gate/during.py` | `38489de74d2f99a9` |
| `gate/agent.py` | `2eb136d7fe467d36` |
| `gate/checks.py` | `8a2fc07f496f17cb` |
| `gate/common.py` | `4a4150354cfc9760` |
| `gate/decide.py` | `228812575f8dac52` |
| `gate/run.py` | `72d563a0b016987b` |
| `gate/evaluate.py` | `f0f252ab1838c86b` |
| `gate/tasks.py` | `5d0e45b43128fc63` |
| `gate/tasks5.py` | `7d10a18613026aa9` |
| `analysis/v5_effort.py` | `d6e56fe173705429` |
| `DURING5.md` | `00854dcf54afe08d` |
| `tasks/fresh5.json` | `313ab5d1f64a36f7` |
| `tasks/fresh5b.json` | `f69be46db4a0b30f` |
| `uv.lock` | `3e0b01c9b9d456ef` |
| `FREEZE5.json` | `3a0a582c46817d8e` |
