"""Evidence packet, the two decision providers, and the gate policies (A, R, B, C, D).

Both providers get byte-identical evidence text and question wording; option order is fixed. The judge question is
a probability (Jev Noul / OpenAI predicate); D's check choice is a Jev Choice / OpenAI choice over available checks.
"""

from __future__ import annotations

import contextlib
import os
import time
import uuid
from dataclasses import dataclass, field

import httpx

from gate.agent import GateDecision, container_manifest, docker
from gate.checks import DESCRIPTIONS, CheckSandbox, changed_files, rule_choice, trajectory_facts
from gate.common import decision_cost, sha

JEV_MODEL = os.environ.get("GATE_JEV_MODEL", "jev-1.14.0")
OAI_DECISION_MODEL = "gpt-6-luna"
TAU = {"jev": 0.5, "oai": 0.5}           # pre-registered; dev may move a provider to 0.3 or 0.7 (see FREEZE.md)
MAX_JUDGED = 2                           # judged submissions per run; a third is accepted

READY_QUESTION = (
    "A coding agent is about to submit the patch shown above for the issue shown above. Answer yes if, based only "
    "on this evidence, the patch most likely fully resolves the issue without breaking existing behavior, so the "
    "agent should submit now. Answer no if the evidence shows a problem, or is too weak to trust the patch, so the "
    "agent should keep working."
)
CHECK_QUESTION = (
    "Before the final decision, exactly one extra check can be run on the submitted patch. Which check would add "
    "the most important evidence that is currently missing about whether the patch resolves the issue?"
)
JUDGE_MESSAGE = (
    "[AUTOMATED REVIEW - not a message from the user]\n"
    "Your submission was not accepted: an automated review of the evidence judged that the patch may not yet "
    "resolve the issue. Keep working: check your change against the issue, fix any problem you find, then "
    "recreate patch.txt and submit again with the same command."
)
# Reproduced verbatim from Zhang, Zhu, Lin, Cardie, Ding and Zhou, "Rethinking Verification in Agent Harnesses",
# arXiv:2610.34577, Appendix E.3, design 9 "Reject completion (automated)". Licensed CC BY 4.0
# (https://creativecommons.org/licenses/by/4.0/). Adaptation: delivered as the submit command's result.
REJECT_MESSAGE = (
    "[AUTOMATED VERIFICATION - not a message from the user]\n"
    "An automated verification pass has determined this task is NOT complete. Keep working; do not finish yet."
)

ISSUE_CHARS, PATCH_CHARS, EVIDENCE_CHARS, CMD_CHARS = 4000, 6000, 1500, 200


def build_packet(issue: str, submission: str, facts: dict, n_calls: int, check: dict | None = None) -> str:
    """The evidence text every judge call sees. Uses only the issue, the patch and the agent's own trajectory."""
    files = changed_files(submission)
    adds = sum(1 for l in submission.splitlines() if l.startswith("+") and not l.startswith("+++"))
    dels = sum(1 for l in submission.splitlines() if l.startswith("-") and not l.startswith("---"))
    clip = lambda text, n: text if len(text) <= n else text[:n] + f"\n[... {len(text) - n} more characters]"
    tail = lambda text, n: text if len(text) <= n else f"[... {len(text) - n} earlier characters]\n" + text[-n:]
    yes = lambda flag: "yes" if flag else "no"
    lines = [
        "## Issue", clip(issue.strip(), ISSUE_CHARS), "",
        f"## Submitted patch ({len(files)} file(s), +{adds} -{dels})",
        clip(submission, PATCH_CHARS) if submission.strip() else "(empty patch)", "",
        "## Agent activity",
        f"Model calls so far: {n_calls}. Commands run: {len(facts['commands'])}.",
        f"Tests run after the last source edit: {yes(facts['tests_after_last_edit'])}.",
        f"Reproduction command rerun after the last source edit: {yes(facts['repro_after_last_edit'])}.",
        "Last 10 commands, with exit codes:",
    ]
    for c in facts["commands"][-10:]:
        command = " ".join(c["command"].split())
        lines.append(f"  [{c['returncode']}] {command[:CMD_CHARS]}")
    evidence = facts.get("latest_evidence")
    if evidence:
        lines += ["Output of the latest test or reproduction command "
                  f"(exit {evidence['returncode']}): {' '.join(evidence['command'].split())[:CMD_CHARS]}",
                  tail(evidence["output"], EVIDENCE_CHARS)]
    lines += ["", "## Extra check"]
    if check is None:
        lines.append("None was run.")
    else:
        lines += [f"Check: {check['name']}. Command: {check['command'][:400]}",
                  f"Exit code: {check['exit_code']}. Runtime: {check['seconds']:.0f} s.", check["output"]]
    return "\n".join(lines)


# -- providers ------------------------------------------------------------------------------------------------
class DecisionError(RuntimeError):
    pass


@dataclass
class Answer:
    value: float | str
    probabilities: dict = field(default_factory=dict)
    latency: float = 0.0
    model: str = ""
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0
    request_id: str = ""


class Provider:
    name = ""
    url = ""

    def headers(self) -> dict:
        raise NotImplementedError

    def ready(self, packet: str) -> Answer:
        raise NotImplementedError

    def choose(self, packet: str, options: dict[str, str]) -> Answer:
        raise NotImplementedError

    def __init__(self, client: httpx.Client | None = None, attempts: int = 4):
        self.client = client or httpx.Client(timeout=60.0)
        self.attempts = attempts

    def _post(self, body: dict) -> tuple[dict, float, str]:
        last = ""
        for attempt in range(self.attempts):
            start = time.time()
            try:
                response = self.client.post(self.url, json=body, headers=self.headers())
            except httpx.TransportError as e:
                last = f"{type(e).__name__}"
            else:
                if response.status_code == 200:
                    return response.json(), time.time() - start, response.headers.get("x-request-id", "")
                last = f"HTTP {response.status_code}: {response.text[:300]}"
                if response.status_code not in (408, 409, 429) and response.status_code < 500:
                    break
                retry_after = response.headers.get("retry-after")
                if retry_after and retry_after.replace(".", "", 1).isdigit():
                    time.sleep(min(float(retry_after), 20))
                    continue
            time.sleep(2 ** attempt)
        raise DecisionError(f"{self.name} decision call failed: {last}")


class JevProvider(Provider):
    name = "jev"
    url = "https://api.typesafe.ai/v1/systemone"

    def __init__(self, model: str = JEV_MODEL, **kwargs):
        super().__init__(**kwargs)
        self.model = model

    def headers(self):
        return {"Authorization": f"Bearer {os.environ['TYPESAFE_API_KEY']}"}

    def _ask(self, packet: str, name: str, question: dict) -> tuple[dict, Answer]:
        data, latency, rid = self._post({"model": self.model, "state": packet, "questions": {name: question}})
        usage = data.get("usage") or {}
        answer = Answer(0.0, latency=latency, model=data.get("model", ""), request_id=rid,
                        input_tokens=usage.get("input_tokens", 0), output_tokens=usage.get("output_tokens", 0))
        answer.cost = decision_cost("jev", answer.input_tokens)
        return data["answers"][name], answer

    def ready(self, packet: str) -> Answer:
        raw, answer = self._ask(packet, "ready", {"type": "noul", "instructions": READY_QUESTION})
        answer.value = float(raw["noul"])
        return answer

    def choose(self, packet: str, options: dict[str, str]) -> Answer:
        raw, answer = self._ask(packet, "check", {"type": "choice", "instructions": CHECK_QUESTION,
                                                  "criteria": dict(options)})
        answer.value, answer.probabilities = raw["choice"], dict(raw.get("probabilities") or {})
        return answer


class OpenAIDecisionsProvider(Provider):
    name = "oai"
    url = "https://api.openai.com/v1/decisions"

    def __init__(self, model: str = OAI_DECISION_MODEL, **kwargs):
        super().__init__(**kwargs)
        self.model = model

    def headers(self):
        return {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"}

    def _ask(self, packet: str, question: dict) -> tuple[dict, Answer]:
        data, latency, rid = self._post({"model": self.model, "input": packet, "questions": [question]})
        raw = data["answers"][0]
        if raw.get("type") == "refusal":
            raise DecisionError(f"oai refused question {question['name']}")
        usage = data.get("usage") or {}
        cached = (usage.get("input_tokens_details") or {}).get("cached_tokens", 0) or 0
        answer = Answer(0.0, latency=latency, model=data.get("model", ""), request_id=rid,
                        input_tokens=usage.get("input_tokens", 0), cached_tokens=cached,
                        output_tokens=usage.get("output_tokens", 0))
        answer.cost = decision_cost(self.model, answer.input_tokens, cached, answer.output_tokens)
        return raw, answer

    def ready(self, packet: str) -> Answer:
        raw, answer = self._ask(packet, {"type": "predicate", "name": "ready", "instructions": READY_QUESTION})
        answer.value = float(raw["probability"])
        return answer

    def choose(self, packet: str, options: dict[str, str]) -> Answer:
        choices = [{"value": name, "description": text} for name, text in options.items()]
        raw, answer = self._ask(packet, {"type": "choice", "name": "check", "instructions": CHECK_QUESTION,
                                         "choices": choices})
        answer.value = raw["choice"]
        answer.probabilities = {p["value"]: p["probability"] for p in raw.get("probabilities") or []}
        return answer


def make_providers() -> dict[str, Provider]:
    return {"jev": JevProvider(), "oai": OpenAIDecisionsProvider()}


# -- gate policies ----------------------------------------------------------------------------------------------
CONFIGS = ("A", "R", "B-jev", "B-oai", "C-jev", "C-oai", "D-jev", "D-oai")


def answer_record(answer: Answer) -> dict:
    return {"model": answer.model, "latency": round(answer.latency, 3), "input_tokens": answer.input_tokens,
            "cached_tokens": answer.cached_tokens, "output_tokens": answer.output_tokens,
            "cost": answer.cost, "request_id": answer.request_id}


@contextlib.contextmanager
def committed(container: str):
    """A temporary image of the agent's container, for a throwaway check sandbox."""
    tag = f"gate-tmp:{uuid.uuid4().hex[:12]}"
    docker("commit", container, tag)
    try:
        yield tag
    finally:
        docker("rmi", "-f", tag, check=False)


class PolicyGate:
    """The gate for one configuration. Called with every submission; records one event per call."""

    def __init__(self, config_id: str, providers: dict[str, Provider] | None = None, env: dict | None = None,
                 tau: dict | None = None):
        if config_id not in CONFIGS:
            raise ValueError(config_id)
        self.config_id = config_id
        self.kind = {"A": "accept", "R": "reject_once"}.get(config_id, "judge")
        self.provider_name = config_id.split("-")[1] if self.kind == "judge" else None
        self.check_mode = {"B": "none", "C": "rule", "D": "model"}.get(config_id[0]) if self.kind == "judge" else None
        self.providers = providers or {}
        self.env = env or {}
        self.tau = (tau or TAU).get(self.provider_name, 0.5) if self.provider_name else None

    def __call__(self, agent, submission: str, action_index: int, outputs: list) -> GateDecision:
        n = len(agent.gate_events) + 1
        event = {"n": n, "config": self.config_id, "submission_sha": sha(submission)}
        start = time.time()
        if self.kind == "accept":
            decision = GateDecision(True)
        elif self.kind == "reject_once":
            decision = GateDecision(False, REJECT_MESSAGE) if n == 1 else GateDecision(True)
        elif n > MAX_JUDGED:
            event["capped"] = True
            decision = GateDecision(True)
        else:
            decision = self._judge(agent, submission, event)
        event.update(accept=decision.accept, t_gate=round(time.time() - start, 3))
        agent.gate_events.append(event)
        decision.event = event
        return decision

    def _judge(self, agent, submission: str, event: dict) -> GateDecision:
        provider = self.providers[self.provider_name]
        issue = agent.extra_template_vars.get("task", "")
        facts = trajectory_facts(agent.messages)
        base_packet = build_packet(issue, submission, facts, agent.n_calls)
        event.update(tests_after_last_edit=facts["tests_after_last_edit"],
                     repro_after_last_edit=facts["repro_after_last_edit"], calls=[], t_decision=0.0, t_check=0.0)
        check = None
        try:
            if self.check_mode != "none":
                check = self._run_check(agent, submission, facts, base_packet, provider, event)
            packet = base_packet if check is None else build_packet(issue, submission, facts, agent.n_calls, check)
            answer = provider.ready(packet)
        except Exception as e:                  # fail open: the run submits, and the error is recorded
            event["error"] = f"{type(e).__name__}: {str(e)[:500]}"
            return GateDecision(True)
        event["calls"].append({"question": "ready", **answer_record(answer)})
        event["t_decision"] += answer.latency
        event["p_ready"] = answer.value
        event["packet_chars"] = len(packet)
        if answer.value >= self.tau:
            return GateDecision(True)
        message = JUDGE_MESSAGE
        if check is not None:
            message += (f"\n\nResult of an extra check run on your submitted patch ({check['name']}):\n"
                        f"$ {check['command'][:400]}\nexit code: {check['exit_code']}\n{check['output']}")
        return GateDecision(False, message)

    def _run_check(self, agent, submission, facts, base_packet, provider, event) -> dict:
        start = time.time()
        before = container_manifest(agent.env.container_id, [])
        choice_latency = 0.0
        with committed(agent.env.container_id) as image, CheckSandbox(image, self.env, submission) as box:
            options = box.options(facts)
            names = list(options)
            if len(names) == 1:
                name, selected_by = names[0], "only option"
            elif self.check_mode == "rule":
                name, selected_by = rule_choice(facts, names), "rule"
            else:
                answer = provider.choose(base_packet, {n: DESCRIPTIONS[n] for n in names})
                event["calls"].append({"question": "check", **answer_record(answer)})
                choice_latency = answer.latency
                name, selected_by = str(answer.value), "model"
                event["choice_probabilities"] = answer.probabilities
            result = box.run(name, options[name]).as_dict()
            event.update(options=names, check=name, selected_by=selected_by, check_exit=result["exit_code"],
                         check_seconds=result["seconds"], patch_applies=box.prep.get("applied"),
                         rule_would_pick=rule_choice(facts, names))
        event["agent_unchanged"] = container_manifest(agent.env.container_id, []) == before
        event["t_decision"] += choice_latency
        event["t_check"] = round(time.time() - start - choice_latency, 3)
        return result
