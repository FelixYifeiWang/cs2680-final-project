"""v5: decisions during coding. The thinking level of each model call is set by a fixed level, a rule, or a
decision model (protocol: DURING5.md).

    uv run python -m gate.during batch --set dev5 --phase v5-dev --arms L,M,H,RS,JS,OS --workers 8
    uv run python -m gate.during batch --set dev5 --phase v5-smoke --tasks psf__requests-1142 --arms L,H,RS,JS,OS

Every run starts from a fresh container and runs the unmodified mini-swe-agent loop; only `reasoning_effort` changes
from call to call. All (task, repeat, arm) jobs share one shuffled queue. v5 has its own budget: the sum of api_cost
over results/raw/v5-*/ledger.jsonl, and no job starts once it passes the cap.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import random
import re
import time
import traceback
from collections import defaultdict

os.environ.setdefault("LITELLM_LOG", "ERROR")
os.environ.setdefault("MSWEA_SILENT_STARTUP", "1")

from minisweagent.exceptions import FormatError, LimitsExceeded, TimeExceeded  # noqa: E402

from gate.agent import GatedAgent  # noqa: E402
from gate.checks import commands_with_results, is_source_edit  # noqa: E402
from gate.common import RESULTS, Ledger, coding_cost, coding_usage, load_keys  # noqa: E402
from gate.decide import JevProvider, OpenAIDecisionsProvider, answer_record  # noqa: E402

ARMS = ("L", "M", "H", "RS", "JS", "OS", "RX", "JX", "OX", "JS3", "JS7", "OS3", "OS7")   # JS7: Jev switch at tau 0.7
READ_ARMS = ("RX", "JX", "OX")              # read-more screen: thinking stays at medium; only the read decision changes
DISPLAY_LIMIT, SHOWN = 10000, 5000          # upstream observation template: full output below 10,000 chars, else
EXCERPT_CHARS = 4000                        # the first and last 5,000; an expanded read appends up to 4,000 more
TAU = {"jev": 0.5, "oai": 0.5}              # pre-registered (DURING5.md); dev may move a provider to 0.3 or 0.7
CAP = 95.0                                  # v5 budget is $100; no job starts past $95
REQUEST_TIMEOUT = 180                       # seconds per model request, every v5 arm (litellm's default is 600; the
                                            # smoke run had one request hang for all 600 s before its retry)
SUBMIT = "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT"
ISSUE_CHARS, MESSAGE_CHARS, CMD_CHARS, OUTPUT_CHARS = 2000, 600, 200, 1500

EFFORT_QUESTION = (
    "A coding agent is working on the issue above and is about to choose its next action. Answer yes if the next "
    "action needs careful, deliberate reasoning: for example understanding the issue and planning an approach, "
    "diagnosing an unexpected error or a failing test, designing or revising a code change, or judging whether the "
    "fix is complete. Answer no if the next action is routine: for example listing, reading or searching files, or "
    "running a command the agent has already planned."
)

READ_QUESTION = (
    "The output of the agent's last command was too long, so its middle was hidden: the agent saw only the beginning "
    "and the end shown above. Answer yes if the hidden middle likely contains information the agent needs for its "
    "next step, for example an error, a failing test, or the part of a file it was looking for. Answer no if the "
    "beginning and the end are enough."
)

TRACEBACK = "Traceback (most recent call last)"
ERROR_LINE_RE = re.compile(r"Traceback \(most recent call last\)|\b\w*Error\b|\bFAILED\b|\bfailed\b")
TEST_FAIL_RE = re.compile(r"AssertionError|\bFAILED\b|^FAIL:|\b[1-9]\d* failed\b", re.M)
# The v4 pattern for a command that runs Python (gate/speed.py PY_RE), repeated here so this module needs no httpx
# judge code.
_POS = (r"(?:^|[;&|(`]|\$\()\s*(?:(?:do|then|else)\s+)?(?:\w+=\S*\s+)*"
        r"(?:(?:sudo|time|timeout\s+\S+|env(?:\s+\w+=\S*)*)\s+)*")
PY_RE = re.compile(_POS + r"(?:\S*/)?(?:python3?(?:\.\d+)?|pytest|py\.test|runtests\.py|bin/test)(?=[\s;&|)`]|$)",
                   re.M)


# -- signals from the trajectory -----------------------------------------------------------------------------------
def last_step(messages: list[dict]) -> list[dict]:
    """The commands of the latest assistant message that had actions, with their results."""
    results = {m.get("tool_call_id"): m for m in messages if m.get("role") == "tool"}
    for m in reversed(messages):
        actions = (m.get("extra") or {}).get("actions") if m.get("role") == "assistant" else None
        if actions:
            out = []
            for action in actions:
                extra = (results.get(action.get("tool_call_id")) or {}).get("extra") or {}
                out.append({"command": action["command"], "returncode": extra.get("returncode"),
                            "output": extra.get("raw_output") or ""})
            return out
    return []


def ran_python(command: str) -> bool:
    return bool(PY_RE.search(command)) and SUBMIT not in command


def failed(c: dict) -> bool:
    """A visible failure: a nonzero exit with output, a traceback, or a test-failure summary from a Python run.
    A silent nonzero exit (grep finding nothing) is not one."""
    out = c["output"] or ""
    if c["returncode"] not in (0, None) and out.strip():
        return True
    return TRACEBACK in out or (ran_python(c["command"]) and bool(TEST_FAIL_RE.search(out)))


def rule_effort(messages: list[dict]) -> str:
    step = last_step(messages)
    if not step:
        return "high"
    return "high" if any(failed(c) or ran_python(c["command"]) for c in step) else "low"


def switch_packet(messages: list[dict], issue: str, n_calls: int) -> str:
    """What a decision model sees before each call: the same text for both providers."""
    commands = commands_with_results(messages)
    clip = lambda text, n: text if len(text) <= n else text[:n] + f"\n[... {len(text) - n} more characters]"
    tail = lambda text, n: text if len(text) <= n else f"[... {len(text) - n} earlier characters]\n" + text[-n:]
    latest = next((m.get("content") or "" for m in reversed(messages) if m.get("role") == "assistant"), "")
    edited = any(is_source_edit(c["command"]) for c in commands)
    lines = ["## Issue", clip(issue.strip(), ISSUE_CHARS), "", "## Progress",
             f"Model calls so far: {n_calls}. Commands run so far: {len(commands)}. "
             f"Source files edited so far: {'yes' if edited else 'no'}."]
    if not commands:
        lines.append("No commands have been run yet.")
        return "\n".join(lines)
    if latest.strip():
        lines.append(f"Latest agent message: {tail(latest.strip(), MESSAGE_CHARS)}")
    lines.append("Last commands, with exit codes:")
    for c in commands[-3:]:
        lines.append(f"  [{c['returncode']}] {' '.join(c['command'].split())[:CMD_CHARS]}")
    last = commands[-1]
    lines += ["", f"## Output of the latest command (exit {last['returncode']})",
              tail(last["output"], OUTPUT_CHARS) if last["output"].strip() else "(no output)"]
    return "\n".join(lines)


# -- policies --------------------------------------------------------------------------------------------------------
class Fixed:
    def __init__(self, level: str):
        self.level = level

    def __call__(self, agent) -> tuple[str, dict | None]:
        return self.level, None


class Rule:
    def __call__(self, agent) -> tuple[str, dict | None]:
        return rule_effort(agent.messages), None


class ModelSwitch:
    """High if the decision model's P(careful reasoning needed) >= tau. A failed call falls back to the rule."""

    def __init__(self, provider, tau: float, name: str):
        self.provider, self.tau, self.name = provider, tau, name

    def __call__(self, agent) -> tuple[str, dict]:
        packet = switch_packet(agent.messages, agent.extra_template_vars.get("task", ""), agent.n_calls)
        record = {"provider": self.name, "call": agent.n_calls + 1, "packet_chars": len(packet)}
        try:
            answer = self.provider.probability(packet, "effort", EFFORT_QUESTION)
        except Exception as e:
            effort = rule_effort(agent.messages)
            record.update(error=f"{type(e).__name__}: {str(e)[:300]}", fallback="rule", effort=effort, cost=0.0,
                          latency=0.0)
            return effort, record
        effort = "high" if answer.value >= self.tau else "low"
        record.update(p=answer.value, effort=effort, **answer_record(answer))
        return effort, record


# -- read more (screen) -----------------------------------------------------------------------------------------------
def hidden_middle(text: str) -> str:
    return text[SHOWN:-SHOWN] if len(text) >= DISPLAY_LIMIT else ""


def middle_excerpt(text: str) -> str:
    """Error lines of the hidden middle with two lines of context each; without error lines, its first part."""
    lines = hidden_middle(text).splitlines()
    hits = [i for i, line in enumerate(lines) if ERROR_LINE_RE.search(line)]
    if hits:
        keep = sorted({j for i in hits for j in range(max(0, i - 2), min(len(lines), i + 3))})
        picked, prev = [], None
        for j in keep:
            if prev is not None and j != prev + 1:
                picked.append("...")
            picked.append(lines[j][:300])
            prev = j
        body = "\n".join(picked)
    else:
        body = "\n".join(line[:300] for line in lines)
    if len(body) > EXCERPT_CHARS:
        body = body[:EXCERPT_CHARS] + "\n[... excerpt cut]"
    return ("\n<elided_excerpt>\nThe harness selected these lines from the hidden middle of the output:\n"
            f"{body}\n</elided_excerpt>")


def read_packet(issue: str, command: str, text: str) -> str:
    middle = hidden_middle(text)
    errors = sum(1 for line in middle.splitlines() if ERROR_LINE_RE.search(line))
    return "\n".join(["## Issue", issue.strip()[:1000], "", "## Command", " ".join(command.split())[:400], "",
                      "## Beginning of the output", text[:1500], "",
                      f"## Hidden middle: {len(middle)} characters, {errors} line(s) that mention an error or failure",
                      "", "## End of the output", text[-1500:]])


class RuleReader:
    """Expand when the hidden middle has error lines (the explicit signal)."""

    def __call__(self, agent, command: str, text: str) -> tuple[str, dict]:
        has_errors = any(ERROR_LINE_RE.search(line) for line in hidden_middle(text).splitlines())
        return (middle_excerpt(text) if has_errors else ""), {"by": "rule", "expanded": has_errors}


class ModelReader:
    """Expand if the decision model's P(the hidden middle matters) >= tau. A failed call falls back to the rule."""

    def __init__(self, provider, tau: float, name: str):
        self.provider, self.tau, self.name = provider, tau, name

    def __call__(self, agent, command: str, text: str) -> tuple[str, dict]:
        issue = agent.extra_template_vars.get("task", "") if agent is not None else ""
        record = {"by": self.name}
        try:
            answer = self.provider.probability(read_packet(issue, command, text), "read_more", READ_QUESTION)
        except Exception as e:
            excerpt, fallback = RuleReader()(agent, command, text)
            record.update(error=f"{type(e).__name__}: {str(e)[:300]}", fallback="rule", expanded=fallback["expanded"],
                          cost=0.0, latency=0.0)
            return excerpt, record
        expanded = answer.value >= self.tau
        record.update(p=answer.value, expanded=expanded, **answer_record(answer))
        return (middle_excerpt(text) if expanded else ""), record


def make_reader(arm: str, providers: dict, tau: dict | None = None):
    tau = tau or TAU
    if arm == "RX":
        return RuleReader()
    if arm in ("JX", "OX"):
        name = "jev" if arm == "JX" else "oai"
        return ModelReader(providers[name], tau[name], name)
    return None


def make_policy(arm: str, providers: dict, tau: dict | None = None):
    tau = tau or TAU
    if arm in READ_ARMS:
        return Fixed("medium")
    if arm in ("L", "M", "H"):
        return Fixed({"L": "low", "M": "medium", "H": "high"}[arm])
    if arm == "RS":
        return Rule()
    if arm in ("JS", "OS", "JS3", "JS7", "OS3", "OS7"):
        name = "jev" if arm.startswith("J") else "oai"
        threshold = int(arm[2]) / 10 if len(arm) == 3 else tau[name]     # the only dev moves DURING5.md allows
        return ModelSwitch(providers[name], threshold, name)
    raise ValueError(f"unknown arm {arm}")


class JevAsk(JevProvider):
    def probability(self, packet: str, name: str, instructions: str):
        raw, answer = self._ask(packet, name, {"type": "noul", "instructions": instructions})
        answer.value = float(raw["noul"])
        return answer


class OaiAsk(OpenAIDecisionsProvider):
    def probability(self, packet: str, name: str, instructions: str):
        raw, answer = self._ask(packet, {"type": "predicate", "name": name, "instructions": instructions})
        answer.value = float(raw["probability"])
        return answer


def make_ask_providers() -> dict:
    return {"jev": JevAsk(), "oai": OaiAsk()}


# -- the agent -------------------------------------------------------------------------------------------------------
class SteeredAgent(GatedAgent):
    """mini's DefaultAgent loop (via GatedAgent with no gate); each model call's reasoning_effort comes from policy."""

    def __init__(self, model, env, *, policy, reader=None, **kwargs):
        super().__init__(model, env, gate=None, **kwargs)
        self.policy = policy
        self.reader = reader
        self.efforts: list[str] = []
        self.decisions: list[dict] = []
        self.reads: list[dict] = []
        self.call_seconds: list[float] = []      # wall time of each model call, retries included
        self.t_decide = 0.0

    def execute_actions(self, message: dict) -> list[dict]:
        """Unchanged without a reader. With one, each output over the display limit gets a read decision, and an
        expanded read appends an excerpt of the hidden middle to that command's tool result."""
        if self.reader is None:
            return super().execute_actions(message)
        actions = message.get("extra", {}).get("actions", [])
        outputs = []
        for action in actions:
            start = time.time()
            try:
                outputs.append(self.env.execute(action))
            finally:
                self.t_cmd += time.time() - start
        observations = self.model.format_observation_messages(message, outputs, self.get_template_vars())
        for i, (action, output) in enumerate(zip(actions, outputs)):
            text = output.get("output") or ""
            if len(text) < DISPLAY_LIMIT or i >= len(observations):
                continue
            start = time.time()
            excerpt, record = self.reader(self, action["command"], text)
            self.t_decide += time.time() - start
            self.reads.append({"call": self.n_calls, **record})
            if excerpt:
                observations[i]["content"] += excerpt
        return self.add_messages(*observations)

    def query(self) -> dict:
        """DefaultAgent.query (mini-swe-agent 2.4.6) with the policy's reasoning_effort passed to the model."""
        if 0 < self.config.step_limit <= self.n_calls or 0 < self.config.cost_limit <= self.cost:
            raise LimitsExceeded({"role": "exit", "content": "LimitsExceeded",
                                  "extra": {"exit_status": "LimitsExceeded", "submission": ""}})
        if 0 < self.config.wall_time_limit_seconds <= int(time.time() - self._start_time):
            raise TimeExceeded({"role": "exit", "content": "TimeExceeded",
                                "extra": {"exit_status": "TimeExceeded", "submission": ""}})
        start = time.time()
        effort, record = self.policy(self)
        self.t_decide += time.time() - start
        if record is not None:
            self.decisions.append(record)
        self.efforts.append(effort)
        self.n_calls += 1
        start = time.time()
        try:
            message = self.model.query(self.messages, reasoning_effort=effort)
        except FormatError as e:
            e.messages[0].setdefault("extra", {})["reasoning_effort"] = effort
            raise
        finally:
            self.t_model += time.time() - start
            self.call_seconds.append(round(time.time() - start, 3))
        message.setdefault("extra", {})["reasoning_effort"] = effort
        self.cost += message["extra"].get("cost", 0.0)
        self.add_messages(message)
        return message


def usage_by_effort(messages: list[dict]) -> dict:
    groups = defaultdict(list)
    for m in messages:
        extra = m.get("extra") or {}
        if extra.get("response") is not None and extra.get("reasoning_effort"):
            groups[extra["reasoning_effort"]].append(m)
    return {effort: coding_usage(ms) for effort, ms in groups.items()}


# -- runs --------------------------------------------------------------------------------------------------------------
def v5_ledgers() -> list:
    return sorted((RESULTS / "raw").glob("v5-*/ledger.jsonl"))


def v5_spent() -> float:
    return sum(r.get("api_cost", 0.0) for path in v5_ledgers() for r in Ledger(path).read())


def run_one(phase, task: dict, repeat: int, arm: str, providers: dict, cap: float = CAP) -> dict | None:
    from minisweagent.environments.docker import DockerEnvironment
    from minisweagent.models import get_model

    from gate.agent import ensure_no_future_history
    from gate.run import mini_config

    if v5_spent() > cap:
        return None
    unit = f"{task['instance_id']}__r{repeat}"
    agent_cfg, model_cfg, env_cfg = mini_config()
    model_cfg = {**model_cfg, "model_kwargs": {**model_cfg["model_kwargs"], "timeout": REQUEST_TIMEOUT}}
    record = {"kind": "run", "unit": unit, "task": task["instance_id"], "repeat": repeat, "arm": arm, "config": arm,
              "image": task["image_name"], "started": time.time()}
    t0 = time.time()
    env = DockerEnvironment(image=task["image_name"], **env_cfg, pull_timeout=1800)
    record["t_env"] = time.time() - t0
    try:
        record["git"] = ensure_no_future_history(env.container_id)
        agent = SteeredAgent(get_model(config=model_cfg), env, policy=make_policy(arm, providers),
                             reader=make_reader(arm, providers), **agent_cfg)
        start = time.time()
        try:
            info = agent.start(task["problem_statement"])
        except Exception as e:
            info = {"exit_status": type(e).__name__, "submission": "", "error": traceback.format_exc()[-2000:]}
        record["wall"] = time.time() - start
        usage = coding_usage(agent.messages)
        coding = coding_cost(usage)
        decision = sum(d.get("cost", 0.0) for d in agent.decisions + agent.reads)
        submitted = info.get("exit_status") == "Submitted"
        record.update(
            exit_status=info.get("exit_status"), submitted=submitted,
            final_sha=phase.save_patch(info.get("submission", "") if submitted else ""),
            n_calls=agent.n_calls, efforts=agent.efforts,
            high_share=sum(e == "high" for e in agent.efforts) / max(1, len(agent.efforts)),
            usage=usage, usage_by_effort=usage_by_effort(agent.messages), coding_cost=coding,
            decision_cost=decision, api_cost=coding + decision, mini_cost=agent.cost,
            t_model=agent.t_model, t_cmd=agent.t_cmd, t_decide=agent.t_decide, call_seconds=agent.call_seconds,
            request_timeout=REQUEST_TIMEOUT,
            decisions=agent.decisions, reads=agent.reads,
            decision_errors=sum(1 for d in agent.decisions + agent.reads if d.get("error")),
            error=info.get("error"))
        (phase.dir / "traj" / f"{unit}__{arm}.json").write_text(
            json.dumps({"messages": agent.messages, "info": {k: v for k, v in info.items() if k != "error"}},
                       default=str))
    except Exception:
        record.update(exit_status="RunError", error=traceback.format_exc()[-3000:], api_cost=0.0)
    finally:
        env.cleanup()
    phase.ledger.write(record)
    return record


def batch(args) -> None:
    from gate.run import Phase, assert_clean_environment
    from gate.tasks import load_tasks

    load_keys()
    assert_clean_environment()
    tasks = [t for name in args.set.split(",") for t in load_tasks(name)]     # e.g. --set fresh5,fresh5b
    if args.tasks:
        tasks = [t for t in tasks if t["instance_id"] in args.tasks.split(",")]
    arms = args.arms.split(",")
    assert all(a in ARMS for a in arms), arms
    phase = Phase(args.phase, args.cap)
    providers = make_ask_providers()
    done = {(r["unit"], r["arm"]) for r in phase.ledger.read() if r["kind"] == "run" and r["exit_status"] != "RunError"}
    todo = [(t, r, a) for r in range(1, args.repeats + 1) for t in tasks for a in arms
            if (f"{t['instance_id']}__r{r}", a) not in done]
    random.Random(args.seed).shuffle(todo)
    print(f"{len(todo)} runs to do; v5 spend so far ${v5_spent():.2f} (cap ${args.cap})", flush=True)
    with cf.ThreadPoolExecutor(args.workers) as pool:
        jobs = [pool.submit(run_one, phase, t, r, a, providers, args.cap) for t, r, a in todo]
        for job in cf.as_completed(jobs):
            try:
                rec = job.result()
            except Exception:
                print(f"job failed: {traceback.format_exc()[-800:]}", flush=True)
                continue
            if rec is None:
                continue
            print(f"{rec['unit']} {rec['arm']}: {rec['exit_status']} calls={rec.get('n_calls')} "
                  f"high={rec.get('high_share', 0):.2f} ${rec.get('api_cost', 0):.3f} {rec.get('wall', 0):.0f}s", flush=True)
    print(f"phase {args.phase}: v5 spend ${v5_spent():.2f}", flush=True)


def effort_check() -> None:
    """One tiny coding-model call per level: each level is accepted and changes reasoning tokens; plus one call per
    decision provider on the effort question."""
    import litellm
    from minisweagent.models.utils.actions_toolcall import BASH_TOOL

    from gate.common import CODING_MODEL
    from gate.run import mini_config
    load_keys()
    _, model_cfg, _ = mini_config()
    ledger = Ledger(RESULTS / "raw" / "v5-checks" / "ledger.jsonl")
    prompt = ("A Python function `def mean(xs): return sum(xs) / len(xs)` crashes on an empty list. Think about the "
              "right fix, then run `echo done` with the bash tool.")
    for effort in ("low", "medium", "high"):
        kwargs = {**model_cfg["model_kwargs"], "reasoning_effort": effort}
        start = time.time()
        r = litellm.completion(model=model_cfg["model_name"], tools=[BASH_TOOL],
                               messages=[{"role": "user", "content": prompt}], **kwargs)
        usage = coding_usage([{"extra": {"response": r.model_dump()}}])
        reasoning = getattr(r.usage.completion_tokens_details, "reasoning_tokens", None)
        ledger.write({"kind": "check", "what": f"effort-{effort}", "served": r.model, "usage": usage,
                      "reasoning_tokens": reasoning, "api_cost": coding_cost(usage), "latency": time.time() - start})
        print(f"{effort}: served {r.model}, reasoning tokens {reasoning}, completion {r.usage.completion_tokens}, "
              f"{time.time() - start:.2f}s", flush=True)
    packet = switch_packet([], "Calling mean([]) raises ZeroDivisionError.", 0)
    for name, provider in make_ask_providers().items():
        a = provider.probability(packet, "effort", EFFORT_QUESTION)
        ledger.write({"kind": "check", "what": f"decision-{name}", **answer_record(a), "p": a.value, "api_cost": a.cost})
        print(f"{name}: served {a.model}, P(yes)={a.value:.3f}, {a.latency:.2f}s, {a.input_tokens} input tokens, "
              f"${a.cost:.6f}", flush=True)
    print(f"coding model {CODING_MODEL}; v5 spend ${v5_spent():.4f}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("effort-check")
    p = sub.add_parser("batch")
    p.add_argument("--set", required=True)
    p.add_argument("--phase", required=True)
    p.add_argument("--arms", default=",".join(ARMS))
    p.add_argument("--repeats", type=int, default=1)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--tasks")
    p.add_argument("--cap", type=float, default=CAP)
    p.add_argument("--seed", type=int, default=2682)
    args = parser.parse_args()
    if args.cmd == "effort-check":
        effort_check()
        return
    if not args.phase.startswith("v5-"):
        raise SystemExit("v5 phases must be named v5-* so their spend counts toward the v5 budget")
    batch(args)


if __name__ == "__main__":
    main()
