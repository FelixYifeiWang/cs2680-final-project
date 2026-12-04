"""Experiment runs: image pulls, shared prefixes, forked branches, and the research-only replay.

    uv run python -m gate.run pull   --set dev
    uv run python -m gate.run batch  --set dev --repeats 2 --phase dev --workers 6 --replay
    uv run python -m gate.run batch  --set dev --tasks psf__requests-1142 --repeats 1 --phase smoke --replay

Everything a run produces goes to results/raw/<phase>/: ledger.jsonl (one record per prefix, branch and replay),
states/ (paused prefixes), patches/ (every submitted patch by hash) and traj/ (branch trajectories).
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import random
import time
import traceback
from pathlib import Path

import yaml

os.environ.setdefault("LITELLM_LOG", "ERROR")
os.environ.setdefault("MSWEA_SILENT_STARTUP", "1")

import minisweagent  # noqa: E402
from minisweagent.environments.docker import DockerEnvironment  # noqa: E402
from minisweagent.models import get_model  # noqa: E402

from gate.agent import (GatedAgent, SubmitPoint, agent_processes, changed_paths, container_manifest,  # noqa: E402
                        docker, ensure_no_future_history, image_volumes, pause_gate)
from gate.checks import CheckSandbox, rule_choice, trajectory_facts  # noqa: E402
from gate.common import CODING_MODEL, RESULTS, ROOT, Ledger, coding_cost, coding_usage, load_keys, sha  # noqa: E402
from gate.decide import CONFIGS, DESCRIPTIONS, PolicyGate, answer_record, build_packet, make_providers  # noqa: E402
from gate.tasks import load_tasks  # noqa: E402

COST_LIMIT = 1.00             # per run, every configuration (upstream default is 3.00)
WALL_LIMIT = 3600             # seconds per run
REPLAY_REPEATS = 5


def mini_config(model: str = CODING_MODEL) -> tuple[dict, dict, dict]:
    """Upstream swebench.yaml, with only the model, cost cap and wall cap changed. `model` swaps only the model name."""
    cfg = yaml.safe_load((Path(minisweagent.__file__).parent / "config/benchmarks/swebench.yaml").read_text())
    agent = {**cfg["agent"], "cost_limit": COST_LIMIT, "wall_time_limit_seconds": WALL_LIMIT}
    model = {**cfg["model"], "model_name": f"openai/{model}",
             "model_kwargs": {"drop_params": True, "parallel_tool_calls": True, "reasoning_effort": "medium"},
             "litellm_model_registry": str(ROOT / "configs/model_registry.json")}
    env = {k: v for k, v in cfg["environment"].items() if k != "environment_class"}
    return agent, model, env


def assert_clean_environment() -> None:
    for name in ("MSWEA_GLOBAL_COST_LIMIT", "MSWEA_GLOBAL_CALL_LIMIT", "MSWEA_COST_TRACKING", "MSWEA_MODEL_NAME"):
        if os.environ.get(name):
            raise RuntimeError(f"{name} is set; unset it so every run uses the frozen configuration")


class Phase:
    def __init__(self, name: str, cap: float):
        self.dir = RESULTS / "raw" / name
        for sub in ("states", "patches", "traj"):
            (self.dir / sub).mkdir(parents=True, exist_ok=True)
        self.ledger = Ledger(self.dir / "ledger.jsonl")
        self.cap = cap

    def save_patch(self, patch: str) -> str:
        digest = sha(patch)
        path = self.dir / "patches" / f"{digest}.diff"
        if not path.exists():
            path.write_text(patch)
        return digest

    def spent(self) -> float:
        return sum(r.get("api_cost", 0.0) for r in self.ledger.read())

    def done(self, kind: str) -> set[tuple]:
        return {(r["unit"], r.get("config")) for r in self.ledger.read() if r["kind"] == kind}


def unit_id(task: dict, repeat: int) -> str:
    return f"{task['instance_id']}__r{repeat}"


def snapshot_tag(unit: str, model: str = CODING_MODEL) -> str:
    """Docker tag of a paused prefix. Prefixes of another coder model get their own repository, so a unit name shared
    with the original coder's prefix never moves that prefix's tag."""
    repo = "gate-snap" if model == CODING_MODEL else "gate-snap-" + model.lower().replace(".", "-")
    return f"{repo}:{unit.lower().replace('__', '-')}"


# -- pulls ---------------------------------------------------------------------------------------------------
def pull(tasks: list[dict]) -> None:
    for task in tasks:
        start = time.time()
        try:
            docker("pull", "-q", task["image_name"], timeout=1800)
            volumes = image_volumes(task["image_name"])
            status = "ok" if volumes in ("null", "{}") else f"HAS VOLUMES {volumes}"
        except Exception as e:
            status = f"FAILED {e}"
        print(f"{task['instance_id']}: {status} ({time.time() - start:.0f}s)", flush=True)


# -- prefix ---------------------------------------------------------------------------------------------------
def run_prefix(phase: Phase, task: dict, repeat: int, model: str = CODING_MODEL) -> dict:
    unit = unit_id(task, repeat)
    agent_cfg, model_cfg, env_cfg = mini_config(model)
    record = {"kind": "prefix", "unit": unit, "task": task["instance_id"], "repeat": repeat, "config": None,
              "image": task["image_name"], "coder_model": model, "started": time.time()}
    env = DockerEnvironment(image=task["image_name"], **env_cfg, pull_timeout=1800)
    try:
        record["volumes"] = image_volumes(task["image_name"])
        record["git"] = ensure_no_future_history(env.container_id)
        agent = GatedAgent(get_model(config=model_cfg), env, gate=pause_gate, **agent_cfg)
        start = time.time()
        point = None
        try:
            info = agent.start(task["problem_statement"])
        except SubmitPoint as p:
            point, info = p, {"exit_status": "Submitted"}
        except Exception as e:
            info = {"exit_status": type(e).__name__, "error": traceback.format_exc()[-2000:]}
        record["wall"] = time.time() - start
        usage = coding_usage(agent.messages)
        record.update(exit_status=info.get("exit_status"), n_calls=agent.n_calls, mini_cost=agent.cost,
                      usage=usage, api_cost=coding_cost(usage, model), t_model=agent.t_model, t_cmd=agent.t_cmd)
        if point is None:
            record.update(submitted=False, submission_sha=phase.save_patch(""), state=None)
        else:
            state = agent.export_state(point)
            paths = changed_paths(env.container_id)
            state.update(unit=unit, task=task["instance_id"], changed_paths=paths,
                         manifest=container_manifest(env.container_id, paths),
                         processes=agent_processes(env.container_id), snapshot=snapshot_tag(unit, model),
                         agent_cfg=agent_cfg, model_cfg=model_cfg, env_cfg=env_cfg)
            t0 = time.time()
            docker("commit", env.container_id, state["snapshot"])
            record["t_snapshot"] = time.time() - t0
            state_path = phase.dir / "states" / f"{unit}.json"
            state_path.write_text(json.dumps(state, default=str))
            record.update(submitted=True, submission_sha=phase.save_patch(point.submission),
                          state=str(state_path.relative_to(phase.dir)), snapshot=state["snapshot"],
                          processes=state["processes"])
    finally:
        env.cleanup()
    phase.ledger.write(record)
    return record


def a_record(prefix: dict) -> dict:
    """Configuration A is the prefix's own submission, unchanged."""
    return {"kind": "branch", "unit": prefix["unit"], "task": prefix["task"], "repeat": prefix["repeat"],
            "config": "A", "final_sha": prefix["submission_sha"], "exit_status": prefix["exit_status"],
            "fallback": False, "gate_events": [], "api_cost": 0.0, "branch_coding_cost": 0.0,
            "decision_cost": 0.0, "t_model": 0.0, "t_cmd": 0.0, "t_gate": 0.0, "n_calls": 0}


# -- branch ---------------------------------------------------------------------------------------------------
def run_branch(phase: Phase, prefix: dict, config: str, providers: dict) -> dict:
    record = {"kind": "branch", "unit": prefix["unit"], "task": prefix["task"], "repeat": prefix["repeat"],
              "config": config, "started": time.time()}
    if not prefix["submitted"]:                        # no submission: no gate ever fires; same outcome as A
        record.update({k: v for k, v in a_record(prefix).items() if k not in record}, note="prefix never submitted")
        phase.ledger.write(record)
        return record
    state = json.loads((phase.dir / prefix["state"]).read_text())
    t0 = time.time()
    env = DockerEnvironment(image=state["snapshot"], **state["env_cfg"])
    try:
        restored = container_manifest(env.container_id, state["changed_paths"])
        record["fidelity_fs"] = restored == state["manifest"]
        record["t_restore"] = time.time() - t0
        if not record["fidelity_fs"]:
            raise RuntimeError(f"restored container differs from the paused one: {restored} vs {state['manifest']}")
        gate = PolicyGate(config, providers, env=state["env_cfg"].get("env", {}))
        agent = GatedAgent(get_model(config=state["model_cfg"]), env, gate=gate, **state["agent_cfg"])
        agent.import_state(state)                      # raises unless the next request payload is identical
        record["fidelity_payload"] = True
        n0, c0, m0 = agent.n_calls, agent.cost, len(agent.messages)
        start = time.time()
        info = agent.resume_pending(state)
        record["wall"] = time.time() - start
        submitted = info.get("exit_status") == "Submitted"
        final = info.get("submission", "") if submitted else agent.submissions[-1]
        usage = coding_usage(agent.messages[m0:])
        decision_cost = sum(c["cost"] for e in agent.gate_events for c in e.get("calls", []))
        record.update(
            exit_status=info.get("exit_status"), fallback=not submitted, final_sha=phase.save_patch(final),
            gate_events=agent.gate_events, n_calls=agent.n_calls - n0, mini_cost=agent.cost - c0, usage=usage,
            branch_coding_cost=coding_cost(usage), decision_cost=decision_cost,
            api_cost=coding_cost(usage) + decision_cost, t_model=agent.t_model, t_cmd=agent.t_cmd,
            t_gate=sum(e.get("t_gate", 0.0) for e in agent.gate_events),
            submissions=[phase.save_patch(s) for s in agent.submissions])
        (phase.dir / "traj" / f"{prefix['unit']}__{config}.json").write_text(
            json.dumps({"messages": agent.messages[m0 - 1:], "info": info}, default=str))
    except Exception as e:
        record.update(exit_status="BranchError", error=traceback.format_exc()[-3000:], api_cost=0.0)
    finally:
        env.cleanup()
    phase.ledger.write(record)
    return record


# -- replay (research only) -----------------------------------------------------------------------------------
def run_replay(phase: Phase, prefix: dict, providers: dict, repeats: int = REPLAY_REPEATS) -> dict:
    """Every candidate check once, then repeated judge calls per provider, on the identical saved state."""
    record = {"kind": "replay", "unit": prefix["unit"], "task": prefix["task"], "repeat": prefix["repeat"],
              "config": None, "started": time.time()}
    state = json.loads((phase.dir / prefix["state"]).read_text())
    submission = state["pending"]["submission"]
    facts = trajectory_facts(state["messages"])
    issue = state["extra_template_vars"]["task"]
    with CheckSandbox(state["snapshot"], state["env_cfg"].get("env", {}), submission) as box:
        options = box.options(facts)
        checks = {name: box.run(name, command).as_dict() for name, command in options.items()}
        record["patch_applies"] = box.prep.get("applied")
    names = list(options)
    record.update(options=names, rule=rule_choice(facts, names), checks=checks,
                  tests_after_last_edit=facts["tests_after_last_edit"],
                  repro_after_last_edit=facts["repro_after_last_edit"], providers={})
    base = build_packet(issue, submission, facts, state["n_calls"])
    cost = 0.0
    for pname, provider in providers.items():
        out = {"ready_none": [], "choice": [], "ready_with": {n: [] for n in names}, "calls": []}
        for _ in range(repeats):
            a = provider.ready(base)
            out["ready_none"].append(a.value)
            out["calls"].append(answer_record(a))
            if len(names) > 1:
                c = provider.choose(base, {n: DESCRIPTIONS[n] for n in names})
                out["choice"].append({"choice": c.value, "probabilities": c.probabilities})
                out["calls"].append(answer_record(c))
            for name in names:
                a = provider.ready(build_packet(issue, submission, facts, state["n_calls"], checks[name]))
                out["ready_with"][name].append(a.value)
                out["calls"].append(answer_record(a))
        cost += sum(c["cost"] for c in out["calls"])
        record["providers"][pname] = out
    record["api_cost"] = cost
    phase.ledger.write(record)
    return record


# -- batch ----------------------------------------------------------------------------------------------------
def batch(args) -> None:
    load_keys()
    assert_clean_environment()
    tasks = load_tasks(args.set)
    if args.tasks:
        wanted = args.tasks.split(",")
        tasks = [t for t in tasks if t["instance_id"] in wanted]
    if args.pilot:
        tasks = [t for t in tasks if t["pilot"]]
    configs = [c for c in (args.configs.split(",") if args.configs else CONFIGS) if c != "A"]
    phase = Phase(args.phase, args.cap)
    providers = make_providers()

    def capped() -> bool:
        if phase.spent() > phase.cap:
            print(f"spend cap ${phase.cap} reached; not starting more jobs", flush=True)
            return True
        return False

    units = [(t, r) for r in range(1, args.repeats + 1) for t in tasks]
    have = {r["unit"]: r for r in phase.ledger.read() if r["kind"] == "prefix"}
    with cf.ThreadPoolExecutor(args.workers) as pool:
        jobs = {pool.submit(run_prefix, phase, t, r): unit_id(t, r)
                for t, r in units if unit_id(t, r) not in have and not capped()}
        for job in cf.as_completed(jobs):
            rec = job.result()
            have[rec["unit"]] = rec
            print(f"prefix {rec['unit']}: {rec['exit_status']} ${rec['api_cost']:.3f} {rec['wall']:.0f}s", flush=True)
    prefixes = [have[unit_id(t, r)] for t, r in units if unit_id(t, r) in have]
    done = phase.done("branch")
    for p in prefixes:
        if (p["unit"], "A") not in done:
            phase.ledger.write(a_record(p))
    todo = [(p, c) for p in prefixes for c in configs if (p["unit"], c) not in done]
    random.Random(args.seed).shuffle(todo)            # interleave configurations so load is shared evenly
    with cf.ThreadPoolExecutor(args.workers) as pool:
        jobs = [pool.submit(run_branch, phase, p, c, providers) for p, c in todo if not capped()]
        for job in cf.as_completed(jobs):
            rec = job.result()
            events = ",".join("ok" if e.get("accept") else "cont" for e in rec.get("gate_events", []))
            print(f"branch {rec['unit']} {rec['config']}: {rec['exit_status']} [{events}] "
                  f"${rec.get('api_cost', 0):.3f}", flush=True)
    if args.replay:
        replayed = {r["unit"] for r in phase.ledger.read() if r["kind"] == "replay"}
        with cf.ThreadPoolExecutor(args.workers) as pool:
            jobs = [pool.submit(run_replay, phase, p, providers) for p in prefixes
                    if p["submitted"] and p["unit"] not in replayed and not capped()]
            for job in cf.as_completed(jobs):
                try:
                    rec = job.result()
                    print(f"replay {rec['unit']}: options {rec['options']} ${rec['api_cost']:.3f}", flush=True)
                except Exception:
                    print(f"replay failed: {traceback.format_exc()[-1500:]}", flush=True)
    print(f"phase {args.phase}: API spend so far ${phase.spent():.2f}", flush=True)


def api_check() -> None:
    """One tiny call per provider and one coding-model call: pinned IDs resolve, parsing works, reasoning is on."""
    import litellm
    load_keys()
    providers = make_providers()
    packet = build_packet("Calling f() raises KeyError when the dict is empty.", "", {
        "commands": [], "tests_after_last_edit": False, "repro_after_last_edit": False, "repro_command": None,
        "latest_evidence": None}, 1)
    for name, provider in providers.items():
        ready = provider.ready(packet)
        choice = provider.choose(packet, {n: DESCRIPTIONS[n] for n in ("existing_tests", "patch_static")})
        print(f"{name}: requested {provider.model}, served {ready.model}; P(ready)={ready.value:.3f} "
              f"in {ready.latency:.2f}s, {ready.input_tokens} input tokens; choice={choice.value} {choice.probabilities}")
    _, model_cfg, _ = mini_config()
    supported = litellm.get_supported_openai_params(model=CODING_MODEL, custom_llm_provider="openai") or []
    from minisweagent.models.utils.actions_toolcall import BASH_TOOL
    response = litellm.completion(model=model_cfg["model_name"], tools=[BASH_TOOL],
                                  messages=[{"role": "user", "content": "Run `echo ok` with the bash tool."}],
                                  **model_cfg["model_kwargs"])
    details = response.usage.completion_tokens_details
    print(f"coding model: served {response.model}; reasoning_effort supported by litellm: "
          f"{'reasoning_effort' in supported}; reasoning tokens {getattr(details, 'reasoning_tokens', None)}; "
          f"usage {response.usage.prompt_tokens}/{response.usage.completion_tokens}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("api-check")
    p_pull = sub.add_parser("pull")
    p_pull.add_argument("--set", required=True)
    p_pull.add_argument("--tasks")
    p_batch = sub.add_parser("batch")
    p_batch.add_argument("--set", required=True)
    p_batch.add_argument("--phase", required=True)
    p_batch.add_argument("--repeats", type=int, default=1)
    p_batch.add_argument("--workers", type=int, default=6)
    p_batch.add_argument("--tasks")
    p_batch.add_argument("--pilot", action="store_true")
    p_batch.add_argument("--configs")
    p_batch.add_argument("--replay", action="store_true")
    p_batch.add_argument("--cap", type=float, default=40.0)
    p_batch.add_argument("--seed", type=int, default=2680)
    args = parser.parse_args()
    if args.cmd == "api-check":
        api_check()
    elif args.cmd == "pull":
        tasks = load_tasks(args.set)
        if args.tasks:
            tasks = [t for t in tasks if t["instance_id"] in args.tasks.split(",")]
        pull(tasks)
    else:
        batch(args)


if __name__ == "__main__":
    main()
