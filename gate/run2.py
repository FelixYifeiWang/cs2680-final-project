"""v2 runs: the same shared prefix, one shared evidence stage per unit, and branches for the v2 configurations.

    uv run python -m gate.run2 batch --set dev2 --repeats 1 --phase dev2 --workers 6
    uv run python -m gate.run2 batch --set eval2 --repeats 2 --phase eval2 --configs R,K,E2,F
    uv run python -m gate.run2 batch --set dev2 --repeats 2 --phase dev2-sr --source-phase dev2 \
        --critic-model gpt-5.4-2026-03-05 --configs KS,RKS
    uv run python -m gate.run2 batch --set dev2 --repeats 2 --phase dev2-sc --coder-model gpt-5.4-2026-03-05 --configs A

Configurations (A is the prefix's own submission, as in v1):
  R   reject once with the published message (v1's gate, unchanged)
  K   reproduced independent critic (arXiv:2610.34577, design 15): its objection and feedback go back to the agent
  K0  ablation of K: the critic's objection triggers R's generic message instead of the critic's feedback
  E2  verified-counterexample repair, no judge: only the critic's failing probes that re-fail on a clean clone with
      exactly the patch, and are not broken probes or environment errors, go back to the agent
  X   existing-test repair, no judge: only regressions (fail with the patch, pass on the base code) go back
  F   fresh attempt: triggered exactly like E2, but a new agent starts from the original repository with the
      verified facts, under the same remaining budget
  RK  every first submission returns once: the critic's feedback when it objects, otherwise R's generic message
  R2  dose-response ablation of R: the first two submissions get R's message, the third is accepted
  FR  fresh restart instead of a targeted continue, on every unit (R's trigger): a new agent starts from the original
      repository with the previous patch and the rejection as facts, under the same remaining budget
v3 (stronger reviewer; run in its own phase on another phase's paused prefixes with --source-phase):
  KS  K's protocol unchanged, with the critic run by the stronger model (--critic-model); the original coder repairs
  RKS RK's protocol unchanged, with the same stronger critic
The stronger model as the coder is a prefix-only phase: --coder-model with --configs A.
Every other gate is single-pass: one return to the agent, then the next submission is accepted.
Evidence is computed once per unit and charged to every configuration that uses it (cost and time).
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import functools
import json
import os
import random
import time
import traceback
from pathlib import Path

from gate.agent import GatedAgent, GateDecision, ensure_no_future_history
from gate.checks import changed_files
from gate.common import CODING_MODEL, RESULTS, Ledger, coding_cost, coding_usage, load_keys, sha
from gate.decide import REJECT_MESSAGE, PolicyGate
from gate.review import (FEEDBACK_TEMPLATE, critic_cost_limit, differential_tests, failing_candidates,
                         feedback_detail, run_critic, verified_failures, verify_probes)
from gate.run import Phase, a_record, assert_clean_environment, mini_config, run_prefix, unit_id
from gate.tasks import load_tasks

CONFIGS2 = ("R", "K", "K0", "E2", "X", "F", "RK", "R2", "FR")
STRONG_REVIEW = {"KS": "K", "RKS": "RK"}   # v3 configuration -> the v2 protocol it runs unchanged
GLOBAL_CAP = 80.0           # dollars of API spend across every phase on this host (the approved runner limit)
VERIFIED_TEMPLATE = (
    "[AUTOMATED VERIFICATION - not a message from the user]\n"
    "Your submitted patch fails the check(s) below. Each was re-run on a clean copy of the repository with exactly "
    "your patch applied.\n\n{items}\n\nFix the code so these checks pass, then recreate patch.txt and submit again."
)
FRESH_REJECT_NOTE = (
    "\n\nNote from a previous attempt at this issue (the repository has been reset to its original state). An "
    "automated verification pass determined that the previous attempt's patch did NOT complete the task. The "
    "previous patch was:\n\n{patch}"
)
FRESH_NOTE = (
    "\n\nNote from a previous attempt at this issue (the repository has been reset to its original state). The "
    "previous attempt changed: {files}. Its patch was checked on a clean copy of the repository and failed the "
    "check(s) below.\n\n{items}"
)


# -- spend --------------------------------------------------------------------------------------------------------
def spend_of(record: dict) -> float:
    """API dollars of one ledger record. Evidence records written before v3 left the critic's final verdict turn out
    of api_cost; mini-swe-agent's own counter (critic_mini_cost) includes it, so the larger of the two is used."""
    cost = record.get("api_cost", 0.0) or 0.0
    if record.get("kind") == "evidence":
        cost = max(cost, record.get("critic_mini_cost", 0.0) or 0.0)
    return cost


def total_spend(root: Path = RESULTS / "raw") -> float:
    """Actual API dollars recorded in every phase ledger on this host."""
    total = 0.0
    for ledger in root.glob("*/ledger.jsonl"):
        for line in ledger.read_text().splitlines():
            if line.strip():
                total += spend_of(json.loads(line))
    return total


def over_cap(phase: Phase) -> bool:
    spent, phase_spent = total_spend(), phase.spent()
    if spent >= GLOBAL_CAP or phase_spent >= phase.cap:
        print(f"spend cap reached (all phases ${spent:.2f} of ${GLOBAL_CAP}, phase ${phase_spent:.2f} of "
              f"${phase.cap}); not starting more jobs", flush=True)
        return True
    return False


# -- evidence -----------------------------------------------------------------------------------------------------
def format_items(failures: list[dict], probe_dir: Path) -> str:
    items = []
    for i, f in enumerate(failures, 1):
        text = f"{i}. $ {f['command'][:1500]}\n   exit code: {f['exit']}\n   output (tail):\n{f['output'][-1500:]}"
        for token in f["command"].split():
            if token.startswith("/tmp/") and (probe_dir / token[5:]).is_file():
                body = (probe_dir / token[5:]).read_text(errors="replace")[:2000]
                text += f"\n   {token}:\n{body}"
        items.append(text)
    return "\n\n".join(items)


def run_evidence(phase: Phase, prefix: dict, critic_model: str | None = None) -> dict:
    """The shared evidence for one paused unit. critic_model=None runs the critic with the coder's own model config;
    otherwise only the model name changes (and the cost cap, scaled to the same token budget)."""
    critic_model = critic_model or CODING_MODEL
    record = {"kind": "evidence", "unit": prefix["unit"], "task": prefix["task"], "repeat": prefix["repeat"],
              "config": None, "critic_model": critic_model, "started": time.time()}
    state = json.loads((phase.dir / prefix["state"]).read_text())
    env_cfg, env = state["env_cfg"], state["env_cfg"].get("env", {})
    submission, task = state["pending"]["submission"], state["extra_template_vars"]["task"]
    probe_dir = phase.dir / "probes" / prefix["unit"]
    model_cfg = {**state["model_cfg"], "model_name": f"openai/{critic_model}"}
    from minisweagent.models import get_model
    try:
        critic = run_critic(state["snapshot"], env_cfg, get_model(config=model_cfg), task, submission, probe_dir,
                            cost_limit=critic_cost_limit(critic_model))
        usage = coding_usage(critic["messages"])
        (phase.dir / "traj" / f"{prefix['unit']}__critic.json").write_text(json.dumps(critic["messages"], default=str))
        t0 = time.time()
        checked = verify_probes(state["snapshot"], env, submission, failing_candidates(critic["commands"]), probe_dir)
        t_verify = time.time() - t0
        x = differential_tests(state["snapshot"], env, submission)
        verdict = critic["verdict"]
        record.update(
            critic_verdict=verdict, critic_exit=critic["exit_status"], critic_calls=critic["n_calls"],
            critic_cost=coding_cost(usage, critic_model), critic_mini_cost=critic["cost"],
            critic_seconds=critic["seconds"],
            critic_mutated=critic["mutated_deliverable"], critic_applied=critic["applied"],
            objection=bool(verdict) and verdict.get("done") is False,
            probes=checked, verified=verified_failures(checked), verify_seconds=t_verify,
            x=x, x_seconds=x["seconds"], api_cost=coding_cost(usage, critic_model))
    except Exception:
        record.update(error=traceback.format_exc()[-3000:], api_cost=0.0)
    phase.ledger.write(record)
    return record


# -- branches -----------------------------------------------------------------------------------------------------
def charged(config: str, ev: dict) -> tuple[float, float]:
    """(dollars, seconds) of shared evidence charged to a configuration."""
    critic = (ev.get("critic_cost", 0.0), ev.get("critic_seconds", 0.0))
    config = STRONG_REVIEW.get(config, config)
    if config in ("K", "K0", "RK"):
        return critic
    if config in ("E2", "F"):
        return critic[0], critic[1] + ev.get("verify_seconds", 0.0)
    if config == "X":
        return 0.0, ev.get("x_seconds", 0.0)
    return 0.0, 0.0


def make_gate(config: str, ev: dict, probe_dir: Path):
    """A single-pass gate for the paused submission; later submissions are accepted."""
    if config == "R":
        return PolicyGate("R")
    if config == "R2":
        def reject_twice(agent, submission, index, outputs):
            n = len(agent.gate_events) + 1
            decision = GateDecision(False, REJECT_MESSAGE) if n <= 2 else GateDecision(True)
            agent.gate_events.append({"n": n, "config": "R2", "submission_sha": sha(submission),
                                      "accept": decision.accept, "t_gate": 0.0})
            return decision
        return reject_twice

    base = STRONG_REVIEW.get(config, config)

    def gate(agent, submission, index, outputs):
        n = len(agent.gate_events) + 1
        event = {"n": n, "config": config, "submission_sha": sha(submission)}
        decision = GateDecision(True)
        if n == 1:
            if base in ("K", "K0") and ev.get("objection"):
                message = REJECT_MESSAGE if base == "K0" else \
                    FEEDBACK_TEMPLATE.format(detail=feedback_detail(ev["critic_verdict"]))
                decision = GateDecision(False, message)
            elif base == "RK":
                message = FEEDBACK_TEMPLATE.format(detail=feedback_detail(ev["critic_verdict"])) \
                    if ev.get("objection") else REJECT_MESSAGE
                decision = GateDecision(False, message)
            elif config == "E2" and ev.get("verified"):
                decision = GateDecision(False, VERIFIED_TEMPLATE.format(items=format_items(ev["verified"], probe_dir)))
            elif config == "X" and ev.get("x", {}).get("regressions"):
                x = ev["x"]
                item = {"command": x["command"], "exit": x["patched_exit"],
                        "output": "Failing only with the patch: " + ", ".join(x["regressions"]) + "\n" + x["patched_output"]}
                decision = GateDecision(False, VERIFIED_TEMPLATE.format(items=format_items([item], probe_dir)))
        event.update(accept=decision.accept, t_gate=0.0)
        agent.gate_events.append(event)
        return decision

    return gate


def fresh_attempt(phase: Phase, prefix: dict, state: dict, ev: dict, note_kind: str = "verified") -> dict:
    """F / FR: a new agent from the original repository, with facts from the first attempt, under the remaining
    budget. F carries the verified failures; FR carries the previous patch and the rejection."""
    from minisweagent.environments.docker import DockerEnvironment
    from minisweagent.models import get_model
    agent_cfg = dict(state["agent_cfg"])
    agent_cfg["step_limit"] = max(1, agent_cfg["step_limit"] - state["n_calls"])
    agent_cfg["cost_limit"] = max(0.01, agent_cfg["cost_limit"] - state["cost"])
    agent_cfg["wall_time_limit_seconds"] = max(60, int(agent_cfg["wall_time_limit_seconds"] - state["elapsed_wall"]))
    probe_dir = phase.dir / "probes" / prefix["unit"]
    if note_kind == "reject":
        note = FRESH_REJECT_NOTE.format(patch=state["pending"]["submission"][:4000] or "(empty patch)")
    else:
        note = FRESH_NOTE.format(files=", ".join(changed_files(state["pending"]["submission"])) or "(none)",
                                 items=format_items(ev["verified"], probe_dir))
    env = DockerEnvironment(image=prefix["image"], **state["env_cfg"], pull_timeout=1800)
    try:
        ensure_no_future_history(env.container_id)
        agent = GatedAgent(get_model(config=state["model_cfg"]), env, gate=None, **agent_cfg)
        try:
            info = agent.start(state["extra_template_vars"]["task"] + note)
        except Exception as e:
            info = {"exit_status": type(e).__name__, "submission": ""}
        submitted = info.get("exit_status") == "Submitted"
        return {"info": info, "agent": agent, "final": info.get("submission", "") if submitted else
                state["pending"]["submission"], "fallback": not submitted, "budget": agent_cfg}
    finally:
        env.cleanup()


def run_branch2(phase: Phase, prefix: dict, config: str, ev: dict) -> dict:
    record = {"kind": "branch", "unit": prefix["unit"], "task": prefix["task"], "repeat": prefix["repeat"],
              "config": config, "started": time.time()}
    dollars, seconds = charged(config, ev)
    record.update(charged_cost=dollars, charged_seconds=seconds)
    if not prefix["submitted"]:
        record.update({k: v for k, v in a_record(prefix).items() if k not in record}, note="prefix never submitted")
        phase.ledger.write(record)
        return record
    state = json.loads((phase.dir / prefix["state"]).read_text())
    try:
        if config in ("F", "FR"):
            if config == "F" and not ev.get("verified"):
                record.update(gate_events=[{"n": 1, "config": "F", "accept": True}], final_sha=prefix["submission_sha"],
                              exit_status="Submitted", fallback=False, api_cost=0.0, t_model=0.0, t_cmd=0.0, t_gate=0.0)
            else:
                start = time.time()
                out = fresh_attempt(phase, prefix, state, ev, "reject" if config == "FR" else "verified")
                agent, usage = out["agent"], coding_usage(out["agent"].messages)
                record.update(gate_events=[{"n": 1, "config": config, "accept": False, "fresh": True}],
                              final_sha=phase.save_patch(out["final"]), exit_status=out["info"].get("exit_status"),
                              fallback=out["fallback"], api_cost=coding_cost(usage), usage=usage,
                              n_calls=agent.n_calls, t_model=agent.t_model, t_cmd=agent.t_cmd, t_gate=0.0,
                              wall=time.time() - start, budget=out["budget"],
                              submissions=[prefix["submission_sha"], phase.save_patch(out["final"])])
                (phase.dir / "traj" / f"{prefix['unit']}__{config}.json").write_text(json.dumps(agent.messages, default=str))
        else:
            record.update(resume_branch(phase, prefix, state, config, ev))
    except Exception:
        record.update(exit_status="BranchError", error=traceback.format_exc()[-3000:], api_cost=0.0)
    phase.ledger.write(record)
    return record


def resume_branch(phase: Phase, prefix: dict, state: dict, config: str, ev: dict) -> dict:
    from minisweagent.environments.docker import DockerEnvironment
    from minisweagent.models import get_model
    from gate.agent import container_manifest
    env = DockerEnvironment(image=state["snapshot"], **state["env_cfg"])
    try:
        if container_manifest(env.container_id, state["changed_paths"]) != state["manifest"]:
            raise RuntimeError("restored container differs from the paused one")
        gate = make_gate(config, ev, phase.dir / "probes" / prefix["unit"])
        agent = GatedAgent(get_model(config=state["model_cfg"]), env, gate=gate, **state["agent_cfg"])
        agent.import_state(state)
        n0, c0, m0 = agent.n_calls, agent.cost, len(agent.messages)
        start = time.time()
        info = agent.resume_pending(state)
        submitted = info.get("exit_status") == "Submitted"
        final = info.get("submission", "") if submitted else agent.submissions[-1]
        usage = coding_usage(agent.messages[m0:])
        (phase.dir / "traj" / f"{prefix['unit']}__{config}.json").write_text(
            json.dumps({"messages": agent.messages[m0 - 1:], "info": info}, default=str))
        return {"exit_status": info.get("exit_status"), "fallback": not submitted, "final_sha": phase.save_patch(final),
                "gate_events": agent.gate_events, "n_calls": agent.n_calls - n0, "usage": usage,
                "api_cost": coding_cost(usage), "t_model": agent.t_model, "t_cmd": agent.t_cmd, "t_gate": 0.0,
                "wall": time.time() - start, "fidelity_fs": True, "fidelity_payload": True,
                "submissions": [phase.save_patch(s) for s in agent.submissions]}
    finally:
        env.cleanup()


# -- v3: another phase's paused prefixes, and the critic model --------------------------------------------------
def check_configs(configs: list[str], critic_model: str | None) -> None:
    """Evidence is computed once per unit and phase, so one phase holds one critic model: the strong-review
    configurations run only with a stronger critic, and the original ones only without."""
    strong = [c for c in configs if c in STRONG_REVIEW]
    if critic_model and critic_model != CODING_MODEL:
        if len(strong) != len(configs):
            raise ValueError(f"--critic-model runs only {sorted(STRONG_REVIEW)}; got {configs}")
    elif strong:
        raise ValueError(f"{strong} need --critic-model (a model other than {CODING_MODEL})")


def imported(phase: Phase, source_dir: Path, prefix: dict) -> dict:
    """A prefix record of another phase, read-only: its state path made relative to this phase, and its submitted
    patch copied here so this phase's grading finds it. The source phase's files are never written."""
    out = dict(prefix, source_phase=source_dir.name)
    if prefix.get("state"):
        out["state"] = os.path.relpath(source_dir / prefix["state"], phase.dir)
    phase.save_patch((source_dir / "patches" / f"{prefix['submission_sha']}.diff").read_text())
    return out


# -- batch --------------------------------------------------------------------------------------------------------
def batch(args) -> None:
    load_keys()
    assert_clean_environment()
    tasks = load_tasks(args.set)
    if args.tasks:
        tasks = [t for t in tasks if t["instance_id"] in args.tasks.split(",")]
    configs = [c for c in (args.configs.split(",") if args.configs else CONFIGS2) if c != "A"]
    check_configs(configs, args.critic_model)
    phase = Phase(args.phase, args.cap)
    (phase.dir / "probes").mkdir(exist_ok=True)
    units = [(t, r) for r in range(1, args.repeats + 1) for t in tasks]
    if args.source_phase:                               # reuse another phase's paused prefixes; run none here
        source_dir = RESULTS / "raw" / args.source_phase
        wanted = {unit_id(t, r) for t, r in units}
        have = {r["unit"]: imported(phase, source_dir, r) for r in Ledger(source_dir / "ledger.jsonl").read()
                if r["kind"] == "prefix" and r["unit"] in wanted}
    else:
        have = {r["unit"]: r for r in phase.ledger.read() if r["kind"] == "prefix"}
    prefix_job = functools.partial(run_prefix, model=args.coder_model)
    with cf.ThreadPoolExecutor(args.workers) as pool:
        jobs = [pool.submit(prefix_job, phase, t, r) for t, r in units
                if not args.source_phase and unit_id(t, r) not in have and not over_cap(phase)]
        for job in cf.as_completed(jobs):
            rec = job.result()
            have[rec["unit"]] = rec
            print(f"prefix {rec['unit']}: {rec['exit_status']} ${rec['api_cost']:.3f} {rec['wall']:.0f}s", flush=True)
    prefixes = [have[unit_id(t, r)] for t, r in units if unit_id(t, r) in have]
    done = phase.done("branch")
    for p in prefixes:
        if (p["unit"], "A") not in done and not args.source_phase:     # A belongs to the phase that ran the prefix
            phase.ledger.write(a_record(p))
    evidence = {r["unit"]: r for r in phase.ledger.read() if r["kind"] == "evidence" and "error" not in r}
    need_evidence = any(c not in ("R", "R2", "FR") for c in configs)
    with cf.ThreadPoolExecutor(args.workers) as pool:
        jobs = [pool.submit(run_evidence, phase, p, args.critic_model) for p in prefixes
                if need_evidence and p["submitted"] and p["unit"] not in evidence and not over_cap(phase)]
        for job in cf.as_completed(jobs):
            ev = job.result()
            evidence[ev["unit"]] = ev
            print(f"evidence {ev['unit']}: objection={ev.get('objection')} verified={len(ev.get('verified') or [])} "
                  f"x={ev.get('x', {}).get('status')} mutated={ev.get('critic_mutated')} ${ev.get('api_cost', 0):.3f} "
                  f"{ev.get('critic_seconds', 0):.0f}s {'ERROR' if 'error' in ev else ''}", flush=True)
    todo = [(p, c) for p in prefixes for c in configs if (p["unit"], c) not in done
            and (c in ("R", "R2", "FR") or not p["submitted"] or p["unit"] in evidence)]
    random.Random(args.seed).shuffle(todo)
    from gate.run import run_branch
    from gate.decide import make_providers
    with cf.ThreadPoolExecutor(args.workers) as pool:
        jobs = []
        for p, c in todo:
            if over_cap(phase):
                break
            if c == "R":
                jobs.append(pool.submit(run_branch, phase, p, "R", make_providers()))
            else:
                jobs.append(pool.submit(run_branch2, phase, p, c, evidence.get(p["unit"], {})))
        for job in cf.as_completed(jobs):
            rec = job.result()
            events = ",".join("ok" if e.get("accept") else "cont" for e in rec.get("gate_events", []))
            print(f"branch {rec['unit']} {rec['config']}: {rec['exit_status']} [{events}] ${rec.get('api_cost', 0):.3f}",
                  flush=True)
    print(f"phase {args.phase}: API ${phase.spent():.2f}; all phases ${total_spend():.2f} of ${GLOBAL_CAP}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("batch")
    p.add_argument("--set", required=True)
    p.add_argument("--phase", required=True)
    p.add_argument("--repeats", type=int, default=1)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--tasks")
    p.add_argument("--configs")
    p.add_argument("--cap", type=float, default=30.0)
    p.add_argument("--seed", type=int, default=2681)
    p.add_argument("--source-phase", help="run branches on this phase's paused prefixes (read-only)")
    p.add_argument("--critic-model", help="critic model for the shared evidence (KS, RKS)")
    p.add_argument("--coder-model", default=CODING_MODEL, help="coder model for new prefixes")
    args = parser.parse_args()
    batch(args)


if __name__ == "__main__":
    main()
