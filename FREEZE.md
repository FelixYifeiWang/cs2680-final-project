# Freeze v1 (before any held-out run)

Frozen 2026-12-03 ~02:38 UTC (time corrected from the file's timestamp; the held-out run began at 02:49 UTC), after the dev phase, before any held-out task ran.

## Frozen settings

- **Agent:** mini-swe-agent 2.4.6 with the upstream `swebench.yaml` prompts and tools. 250 steps, a $1.00 cost cap and a 3600 s wall cap.
- **Coding model:** `openai/gpt-5.4-mini-2026-03-17` with `reasoning_effort: medium`, `parallel_tool_calls: true` and `drop_params: true`.
- **Judges:**
  - Jev `jev-1.14.0`, served as `jev-1.14.0`.
  - OpenAI Decisions `gpt-6-luna`, served as `gpt-6-luna`.
  - Question wording, option order and the evidence packet are as in `gate/decide.py`.
- **τ:** 0.5 for both providers, the pre-registered value.
  - Dev reason: all 10 dev checkpoints resolved, so there was no failing state to calibrate against.
  - So 0.5 cannot be shown to be "clearly miscalibrated", and the rule allowed no move.
  - Mean P(ready) on those correct dev patches was 0.54 for Jev and 0.59 for OpenAI, both B arm.
- **Judged submissions:** at most 2 per run; a third is accepted. Checks are capped at 180 s and a 3k-character output tail.
- **C's rule and check menu:** as in `gate/checks.py`. Edit detection was fixed during the smoke test, before dev: inline Python scripts count as edits only when they write files.
- **Statistics:** as in `gate/analyze.py`, written before any held-out run.

## What dev showed (for the record, not used to tune)

- All 80 dev runs completed: no branch errors, no fallbacks, and fork fidelity held on every branch.
- **Resolve rate:** 1.0 for every configuration except D-jev, which had 0.9: one continue turned a correct patch into a wrong one.
- **Cost per run:** A $0.031. Increments over A ranged from R +$0.069 to C-oai +$0.012.

## Code hash

SHA-256 of `gate/*.py`, `configs/model_registry.json`, `tasks/*.json`, `pyproject.toml` and `uv.lock`, in sorted path
order, each as path, NUL, bytes, NUL:

`d58cc3e0038aed0cd59ad6ba00f954a4f18a3a075db88d56bb53046a8ed8d9ee`

```bash
uv run python -c "import hashlib,pathlib as p;fs=sorted([*p.Path('gate').glob('*.py'),p.Path('configs/model_registry.json'),*p.Path('tasks').glob('*.json'),p.Path('pyproject.toml'),p.Path('uv.lock')]);h=hashlib.sha256();[h.update(str(f).encode()+b'\0'+f.read_bytes()+b'\0') for f in fs];print(h.hexdigest())"
```

## Held-out protocol

- **Pilot:** the 10 tasks marked `pilot` in `tasks/heldout.json`, repeat 1, all 8 configurations, phase `heldout`.
- **Full run:** the remaining units under the same freeze, in the same phase, to 20 tasks × 2 repeats.
- **If anything frozen changes after a held-out run,** the tasks already run move to dev, and reserves replace them in order.
