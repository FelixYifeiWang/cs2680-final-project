"""GatedAgent: mini-swe-agent 2.4.6's DefaultAgent with a hook at every submission, plus fork support.

A run with no gate behaves exactly like DefaultAgent. A gate is called with each submission and either accepts
it (the Submitted exception propagates, as upstream) or returns a message that becomes the submit command's tool
result, so the agent keeps working in the same trajectory.

The shared-prefix design pauses a run at its first submission (SubmitPoint), saves the agent state, and commits
the container. Branches restore both and continue from that exact point.
"""

from __future__ import annotations

import json
import subprocess
import time
import traceback
from dataclasses import dataclass, field
from typing import Callable

from minisweagent.agents.default import DefaultAgent
from minisweagent.exceptions import FormatError, InterruptAgentFlow, Submitted

from gate.common import sha


@dataclass
class GateDecision:
    accept: bool
    message: str = ""            # shown to the agent as the submit command's result when not accepted
    event: dict = field(default_factory=dict)


class SubmitPoint(Exception):
    """Raised by the prefix gate: the run pauses at its first submission so it can be forked."""

    def __init__(self, submission: str, action_index: int, outputs: list[dict]):
        super().__init__("submit point")
        self.submission = submission
        self.action_index = action_index
        self.outputs = outputs


def pause_gate(agent, submission, action_index, outputs):
    raise SubmitPoint(submission, action_index, outputs)


Gate = Callable[["GatedAgent", str, int, list], GateDecision]


class GatedAgent(DefaultAgent):
    def __init__(self, model, env, *, gate: Gate | None = None, **kwargs):
        super().__init__(model, env, **kwargs)
        self.gate = gate
        self.submissions: list[str] = []
        self.gate_events: list[dict] = []
        self.t_model = 0.0      # seconds inside model queries
        self.t_cmd = 0.0        # seconds inside env.execute

    # -- timing -------------------------------------------------------------------------------------------
    def query(self) -> dict:
        start = time.time()
        try:
            return super().query()
        finally:
            self.t_model += time.time() - start

    # -- the submission hook -------------------------------------------------------------------------------
    def execute_actions(self, message: dict) -> list[dict]:
        """As DefaultAgent.execute_actions, one action at a time, with the gate called on a submission."""
        actions = message.get("extra", {}).get("actions", [])
        outputs: list[dict] = []
        for index, action in enumerate(actions):
            start = time.time()
            try:
                output = self.env.execute(action)
            except Submitted as submitted:
                self.t_cmd += time.time() - start
                submission = submitted.messages[0]["extra"]["submission"]
                self.submissions.append(submission)
                decision = self.gate(self, submission, index, outputs) if self.gate else GateDecision(True)
                if decision.accept:
                    raise submitted
                return self.observe_gate(message, outputs, decision.message)
            self.t_cmd += time.time() - start
            outputs.append(output)
        return self.add_messages(*self.model.format_observation_messages(message, outputs, self.get_template_vars()))

    def observe_gate(self, message: dict, outputs: list[dict], gate_message: str) -> list[dict]:
        """Tool results for an interrupted step: the outputs so far, the gate's message for the submit call,
        and mini's standard "action was not executed" for any later calls in the same message."""
        outputs = outputs + [{"output": gate_message, "returncode": 0, "exception_info": ""}]
        return self.add_messages(*self.model.format_observation_messages(message, outputs, self.get_template_vars()))

    # -- the run loop --------------------------------------------------------------------------------------
    def start(self, task: str, **kwargs) -> dict:
        """DefaultAgent.run's set-up, then the loop."""
        self.extra_template_vars |= {"task": task, **kwargs}
        self.messages = []
        self.add_messages(
            self.model.format_message(role="system", content=self._render_template(self.config.system_template)),
            self.model.format_message(role="user", content=self._render_template(self.config.instance_template)),
        )
        return self.loop()

    def loop(self) -> dict:
        """DefaultAgent.run's loop (mini-swe-agent 2.4.6), unchanged except that SubmitPoint passes through."""
        while True:
            try:
                self.step()
                self.n_consecutive_format_errors = 0
            except FormatError as e:
                self.cost += e.messages[0].get("extra", {}).get("cost", 0.0)
                self.n_consecutive_format_errors += 1
                if 0 < self.config.max_consecutive_format_errors <= self.n_consecutive_format_errors:
                    self.add_messages(
                        *e.messages,
                        {
                            "role": "exit",
                            "content": "RepeatedFormatError",
                            "extra": {"exit_status": "RepeatedFormatError", "submission": ""},
                        },
                    )
                else:
                    self.add_messages(*e.messages)
            except InterruptAgentFlow as e:
                self.add_messages(*e.messages)
            except SubmitPoint:
                raise
            except Exception as e:
                self.handle_uncaught_exception(e)
                raise
            finally:
                self.save(self.config.output_path)
            if self.messages[-1].get("role") == "exit":
                break
        return self.messages[-1].get("extra", {})

    # -- fork support ---------------------------------------------------------------------------------------
    def payload_sha(self) -> str:
        """Hash of the exact message payload the next model request would send."""
        payload = self.model._prepare_messages_for_api(self.messages)
        return sha(json.dumps(payload, sort_keys=True, default=str))

    def export_state(self, point: SubmitPoint) -> dict:
        return {
            "messages": self.messages,
            "n_calls": self.n_calls,
            "cost": self.cost,
            "n_consecutive_format_errors": self.n_consecutive_format_errors,
            "elapsed_wall": time.time() - self._start_time,
            "extra_template_vars": self.extra_template_vars,
            "t_model": self.t_model,
            "t_cmd": self.t_cmd,
            "pending": {"submission": point.submission, "action_index": point.action_index, "outputs": point.outputs},
            "payload_sha": self.payload_sha(),
        }

    def import_state(self, state: dict) -> None:
        self.messages = json.loads(json.dumps(state["messages"]))
        self.n_calls = state["n_calls"]
        self.cost = state["cost"]
        self.n_consecutive_format_errors = state["n_consecutive_format_errors"]
        self._start_time = time.time() - state["elapsed_wall"]
        self.extra_template_vars = dict(state["extra_template_vars"])
        self.submissions = [state["pending"]["submission"]]
        if self.payload_sha() != state["payload_sha"]:
            raise RuntimeError("Restored messages would not send the same next request as the original run")

    def resume_pending(self, state: dict) -> dict:
        """Process the paused submission through this agent's gate, then continue the loop.
        Returns the final exit extra (exit_status, submission)."""
        pending = state["pending"]
        decision = self.gate(self, pending["submission"], pending["action_index"], pending["outputs"]) \
            if self.gate else GateDecision(True)
        if decision.accept:
            return {"exit_status": "Submitted", "submission": pending["submission"]}
        self.observe_gate(self.messages[-1], list(pending["outputs"]), decision.message)
        self.n_consecutive_format_errors = 0       # the interrupted step completed cleanly, as in loop()
        try:
            return self.loop()
        except Exception as e:                      # keep the run's record; the caller falls back
            return {"exit_status": type(e).__name__, "submission": "", "traceback": traceback.format_exc()}


# -- docker helpers -----------------------------------------------------------------------------------------
def docker(*args: str, input: str | None = None, timeout: int = 600, check: bool = True) -> str:
    result = subprocess.run(["docker", *args], input=input, capture_output=True, text=True, timeout=timeout,
                            errors="replace")
    if check and result.returncode != 0:
        raise RuntimeError(f"docker {' '.join(args[:3])} failed: {result.stderr.strip()[:500]}")
    return result.stdout


def image_volumes(image: str) -> str:
    return docker("image", "inspect", "-f", "{{json .Config.Volumes}}", image).strip()


def changed_paths(container: str) -> list[str]:
    """Files added or changed in the container's writable layer (docker diff A/C entries)."""
    paths = []
    for line in docker("diff", container).splitlines():
        kind, _, path = line.partition(" ")
        if kind in ("A", "C") and not path.startswith(("/proc", "/sys", "/dev")):
            paths.append(path)
    return sorted(paths)


# Read-only: --no-optional-locks stops git from refreshing .git/index while we look. The index's raw bytes hold
# stat data that a fresh container rewrites, so they are left out of the file hash; its meaning is covered by the
# staged diff.
MANIFEST_SCRIPT = r"""
cd /testbed
g="git --no-optional-locks"
echo "status $($g status --porcelain=v1 -uall | sha256sum | cut -c1-64)"
echo "diff $($g diff --binary | sha256sum | cut -c1-64)"
echo "staged $($g diff --cached --binary | sha256sum | cut -c1-64)"
echo "untracked $($g ls-files -o --exclude-standard -z | xargs -0 -r sha256sum | sha256sum | cut -c1-64)"
grep -v -x '/testbed/.git/index' | tr '\n' '\0' \
  | xargs -0 -r -n 200 sh -c 'for p; do [ -f "$p" ] && [ ! -L "$p" ] && sha256sum "$p"; done' _ 2>/dev/null \
  | sha256sum | cut -c1-64 | sed 's/^/files /'
"""


def container_manifest(container: str, paths: list[str]) -> dict:
    """Hashes of /testbed's git state and of the given files' contents, computed inside the container."""
    out = docker("exec", "-i", container, "bash", "-c", MANIFEST_SCRIPT, input="\n".join(paths) + "\n")
    return dict(line.split(" ", 1) for line in out.strip().splitlines())


def agent_processes(container: str) -> list[str]:
    """Processes other than the container's sleep and this ps: anything the agent left running."""
    out = docker("exec", container, "ps", "-eo", "pid=,args=", check=False)
    procs = []
    for line in out.strip().splitlines():
        pid, _, args = line.strip().partition(" ")
        if pid == "1" or args.startswith(("ps ", "sleep ")):
            continue
        procs.append(args)
    return procs


GIT_LEAK = "cd /testbed && git log --all --reflog --oneline --not HEAD 2>/dev/null | wc -l"
GIT_SANITIZE = r"""
cd /testbed
cur=$(git symbolic-ref -q HEAD || true)
git remote | xargs -r -n1 git remote remove
git tag -l | xargs -r git tag -d >/dev/null
git for-each-ref --format='%(refname)' | while read -r r; do [ "$r" = "$cur" ] || git update-ref -d "$r"; done
git reflog expire --expire=now --all && git gc --prune=now -q
git log --all --reflog --oneline --not HEAD | wc -l
"""


def ensure_no_future_history(container: str) -> dict:
    """Assert no commit beyond the base is reachable in /testbed; remove such refs if any are."""
    before = int(docker("exec", container, "bash", "-c", GIT_LEAK).strip() or 0)
    if before == 0:
        return {"future_commits": 0, "sanitized": False}
    after = int(docker("exec", container, "bash", "-c", GIT_SANITIZE).strip().splitlines()[-1])
    if after != 0:
        raise RuntimeError(f"{after} future commits still reachable after sanitizing")
    return {"future_commits": before, "sanitized": True}
