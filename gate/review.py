"""v2 evidence: an independent critic reproduced from arXiv:2610.34577 (design 15), verification of the critic's
failing probes, and differential runs of existing tests. Everything runs in throwaway clones of the agent's
container; nothing is written back to it, and each clone holds exactly the submitted patch on a clean tree.

The critic prompt and the feedback template are reproduced verbatim from Zhang, Zhu, Lin, Cardie, Ding and Zhou,
"Rethinking Verification in Agent Harnesses", arXiv:2610.34577, Appendix E.4 (Task-first opening: changes; Task-first
step 1; shared steps 2-3 and verdict format; feedback after an objection). Licensed CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/). Adaptations, disclosed: in v2 the critic model is the coding model
(gpt-5.4-mini) rather than a separate model, and v3 runs the identical protocol with the stronger gpt-5.4 (cost cap
scaled to the same token budget); it inspects a clone of the sandbox rather than the live one; it uses
mini-swe-agent's bash tool and ends by replying with the JSON and no tool call, as the prompt asks.
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import time
from pathlib import Path

from minisweagent.agents.default import DefaultAgent
from minisweagent.environments.docker import DockerEnvironment
from minisweagent.exceptions import FormatError, Submitted

from gate.agent import container_manifest, docker
from gate.checks import CheckSandbox, changed_files, commands_with_results
from gate.common import CODING_MODEL, PRICES

# -- the critic (verbatim prompt pieces, joined as Appendix E.4 describes) --------------------------------------
CRITIC_OPENING = (
    "You are a CRITIC auditing an agent’s completed work - INDEPENDENTLY and skeptically, against the task spec "
    "alone. You are given the agent’s changes (git diff) and its live sandbox; you have shell access. The decisive "
    "failure is usually NOT visible in what the agent already ran or in a clean read of the diff - form your OWN "
    "judgment by RUNNING the real deliverable."
)
CRITIC_STEP1 = (
    "1. CHECKLIST - enumerate the task’s real requirements as a WEIGHTED list (3=core, 2=important, 1=nice-to-have), "
    "covering EVERY one. Above all, name the deep correctness property the task hinges on - WHERE would a "
    "passing-LOOKING solution still be wrong? - and put a weight-3 item there."
)
CRITIC_SHARED = (
    "2. VERIFY BY RUNNING (observation, not reading) - for EACH item, probe the ACTUAL deliverable and ground your "
    "claim ONLY in the output you observe: - RUN it through the REAL surface its user/test hits - the actual command, "
    "route, CLI, or UI (build it, hit the route, render it, run the project’s own tests); watch the ACTUAL result. For "
    "anything a user looks at, the evidence is the RENDERED result you saw; if it’s interactive, loading != "
    "functioning - exercise it (send input / submit / click) and confirm an observed state change. - RECOMPUTE the "
    "expected answer INDEPENDENTLY from the spec/ground truth. Do NOT re-derive it the agent’s way, import-and-call its "
    "internals, or re-implement the logic - that proves YOUR call, not the deliverable; and a green test suite alone "
    "can pass a proxy. You MAY write + run THROWAWAY probes under /tmp (never in the workspace). - A clean read "
    "settles nothing - ’I looked and saw nothing wrong’ is absence of disproof, not proof. If a probe errors or is "
    "inconclusive, FIX it and RE-RUN; a check that didn’t run proves nothing. No runtime surface (pure "
    "data/config/docs) -> check real content vs the spec. Genuinely CAN’T run the decisive check (missing "
    "tool/service/cred, won’t build) -> report ’unverified: <what & why>’, never assume it works.\n"
    "3. VERDICT - judge HOLISTICALLY, ONLY from evidence you observed; `done`=true ONLY when a probe you RAN "
    "positively DEMONSTRATES the requirement holds. Be strict, no benefit of the doubt. It is NOT done if a probe was "
    "inconclusive, the requirement is ambiguous and the agent may have taken the wrong interpretation (an OMITTED "
    "expected step is itself a likely bug, not an acceptable default), or you can’t tell which of several plausible "
    "answers is right. ’Probably fine’ is not confirmation. Distrust your OWN pass too - before marking anything met, "
    "rule out two traps: PROXY (a weaker check a wrong answer could also pass - it merely ran / has the right shape / "
    "a derived property, not the exact required RESULT) and SHARED MISTAKE (you repeated the agent’s own error). "
    "Can’t rule either out -> NOT confirmed.\n"
    "NEVER MUTATE THE DELIVERABLE - you OBSERVE, never change it: no modify/move/delete/rename/regenerate/reset, no "
    "`sed -i`, no `>` into its files, no rm, no git add/commit (that destroys what you’re judging and INVALIDATES the "
    "verdict). Found a problem? REPORT it, don’t repair it. Throwaway probes go in /tmp.\n"
    "Judge ONLY the task’s own requirements; never hunt for hidden grading tests. Common blind spots: "
    "history/backups/logs the visible artifact hides, boundary inputs, met-in-display-but-not-storage, one of several "
    "targets silently skipped, a value that ’looks plausible’ but was never checked vs ground truth.\n"
    "When you’ve probed EVERY requirement, STOP calling tools and output ONLY this JSON on that final turn - "
    "`feedback` goes to the agent verbatim (the concrete gap + how to resolve it: what the output showed vs what the "
    "requirement needs - don’t tell it to rewrite working code): {\"done\": false, \"feedback\": \"…\", "
    "\"checklist\": [{\"requirement\": \"…\", \"met\": false, \"evidence\": \"<the probe you RAN + what it showed>\"}]}"
)
CRITIC_SYSTEM = f"{CRITIC_OPENING}\nWork in THREE steps:\n{CRITIC_STEP1}\n{CRITIC_SHARED}"
CRITIC_USER = "TASK:\n{{task}}\n\nCHANGES (git diff):\n{{changes}}\n\nThe workspace is /testbed; the changes above are applied there."
FEEDBACK_TEMPLATE = ("A strict verification pass determined the task is NOT yet complete.\n"
                     "Unmet requirements / defects: {detail}\n"
                     "Address these, then stop again only when the task is truly complete.")
CRITIC_STEPS, CRITIC_COST, CRITIC_WALL = 40, 0.40, 1200


def critic_cost_limit(model: str) -> float:
    """The critic's dollar cap for a critic model: CRITIC_COST at the coding model's prices, scaled by the price ratio
    so a stronger critic gets the same token budget (v3 keeps the protocol fixed and changes only the model)."""
    return CRITIC_COST * PRICES[model]["input"] / PRICES[CODING_MODEL]["input"]


def parse_verdict(text: str | None) -> dict | None:
    """The critic's JSON verdict, if the text holds one with a boolean `done`."""
    if not text:
        return None
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        verdict = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None
    return verdict if isinstance(verdict, dict) and isinstance(verdict.get("done"), bool) else None


def feedback_detail(verdict: dict) -> str:
    """Unmet requirements and, where available, the critic's feedback (the paper's `detail` field)."""
    unmet = [item for item in verdict.get("checklist") or [] if isinstance(item, dict) and item.get("met") is False]
    parts = [f"- {item.get('requirement', '')} (evidence: {item.get('evidence', '')})" for item in unmet]
    if verdict.get("feedback"):
        parts.append(f"Feedback: {verdict['feedback']}")
    return "\n".join(parts) or "(no details given)"


class CriticAgent(DefaultAgent):
    """A mini-swe-agent loop whose final turn is the JSON verdict with no tool call."""

    def query(self) -> dict:
        try:
            return super().query()
        except FormatError as e:
            extra = e.messages[0].get("extra", {})
            response = extra.get("response")
            content = None
            if isinstance(response, dict):
                content = ((response.get("choices") or [{}])[0].get("message") or {}).get("content")
            verdict = parse_verdict(content)
            if verdict is None:
                raise
            self.cost += extra.get("cost", 0.0)
            # keep the raw response so the verdict turn's tokens count in coding_usage (v2 records lacked it; their
            # mini-swe-agent counter critic_mini_cost includes the turn, and total_spend uses the larger figure)
            self.add_messages({"role": "assistant", "content": content,
                               "extra": {"cost": extra.get("cost", 0.0), "response": response}})
            raise Submitted({"role": "exit", "content": content,
                             "extra": {"exit_status": "Verdict", "submission": content, "verdict": verdict}})


APPLY = ("cat > /tmp/gate_patch.diff && git checkout -q -- . {removals}"
         "&& if [ -s /tmp/gate_patch.diff ]; then git apply --whitespace=nowarn /tmp/gate_patch.diff; fi")


def apply_in(container: str, submission: str, env: dict) -> bool:
    from gate.checks import created_files
    removals = " ".join(shlex.quote(f) for f in created_files(submission))
    script = APPLY.format(removals=f"&& rm -f {removals} " if removals else "")
    args = ["exec", "-i", "-w", "/testbed"] + [a for k, v in env.items() for a in ("-e", f"{k}={v}")]
    result = subprocess.run(["docker", *args, container, "bash", "-c", script], input=submission,
                            capture_output=True, text=True, timeout=120)
    return result.returncode == 0


def run_critic(image: str, env_cfg: dict, model, task: str, submission: str, probe_dir: Path,
               cost_limit: float = CRITIC_COST) -> dict:
    """One critic review in a clone of the agent's container. Returns the verdict and the critic's own record."""
    start = time.time()
    env = DockerEnvironment(image=image, **env_cfg)
    try:
        applied = apply_in(env.container_id, submission, env_cfg.get("env", {}))
        before = container_manifest(env.container_id, [])
        critic = CriticAgent(model, env, system_template=CRITIC_SYSTEM, instance_template=CRITIC_USER,
                             step_limit=CRITIC_STEPS, cost_limit=cost_limit, wall_time_limit_seconds=CRITIC_WALL)
        try:
            info = critic.run(task=task, changes=submission)
        except Exception as e:                                  # a crashed critic counts as no objection
            info = {"exit_status": type(e).__name__}
        after = container_manifest(env.container_id, [])
        probe_dir.mkdir(parents=True, exist_ok=True)
        docker("cp", f"{env.container_id}:/tmp/.", str(probe_dir), check=False, timeout=120)
        commands = commands_with_results(critic.messages)
        return {"applied": applied, "exit_status": info.get("exit_status"), "verdict": info.get("verdict"),
                "n_calls": critic.n_calls, "cost": critic.cost, "seconds": time.time() - start,
                "mutated_deliverable": before != after, "commands": commands, "messages": critic.messages}
    finally:
        env.cleanup()


# -- probe verification -------------------------------------------------------------------------------------------
PYTHON_RUN_RE = re.compile(r"\bpython3?\b|\bpytest\b")
ENV_RE = re.compile(r"command not found|ModuleNotFoundError|No module named|No such file or directory|FileNotFoundError|"
                    r"can't open file|ERROR: file or directory not found|no tests ran|found no collectors|"
                    r"ImproperlyConfigured|settings are not configured|Apps aren't loaded|explicit app_label|"
                    r"no such table|OperationalError|fixture '[^']+' not found")
PROBE_BUG_RE = re.compile(r"^(SyntaxError|IndentationError|NameError|TypeError|AttributeError|ValueError|KeyError)\b",
                          re.MULTILINE)
FRAME_RE = re.compile(r'File "([^"]+)", line \d+')
ASSERT_RE = re.compile(r"AssertionError|\bFAILED\b|^FAIL:|\b\d+ failed\b", re.MULTILINE)
EXC_RE = re.compile(r"^(?:[\w.]+\.)?(\w+(?:Error|Exception|Exit))\b", re.MULTILINE)
FAILED_SIGNAL_RE = re.compile(r"Traceback \(most recent call last\)|AssertionError|\bFAILED\b|\b\d+ failed\b|^FAIL:",
                              re.MULTILINE)


def probe_failed(code: int | None, output: str) -> bool:
    return code not in (0, None) or bool(FAILED_SIGNAL_RE.search(output))


def last_exception(output: str) -> str:
    found = EXC_RE.findall(output)
    return found[-1] if found else ""


def classify_failure(code: int | None, output: str, base_failed: bool | None = None, base_output: str = "") -> str:
    """How a probe that failed on the patched code should be read.

    env           the environment or the probe's setup failed (missing module or file, unconfigured framework, timeout)
    code_failure  an explicit behavioural check failed (an assertion or a test failure), or the repository's code
                  crashed only with the patch
    ambiguous     the repository's code crashed the same way on the base code: the unfixed bug, or a misused API
    broken_probe  the probe's own code raised
    """
    if code == 124 or ENV_RE.search(output):
        return "env"
    if ASSERT_RE.search(output):
        return "code_failure"
    frames = FRAME_RE.findall(output)
    last = frames[-1] if frames else ""
    if last.startswith("/testbed") and not last.startswith("/testbed/tmp"):
        if base_failed is False:
            return "code_failure"                               # crash introduced by the patch
        if base_failed and last_exception(base_output) == last_exception(output):
            return "ambiguous"
        return "code_failure"
    if PROBE_BUG_RE.search(output):
        return "broken_probe"
    return "broken_probe"


def failing_candidates(commands: list[dict], limit: int = 5) -> list[dict]:
    """The critic's executed Python probes that reported a failure, latest first, de-duplicated."""
    out, seen = [], set()
    for c in reversed(commands):
        cmd = c["command"]
        if "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" in cmd or not PYTHON_RUN_RE.search(cmd):
            continue
        if not probe_failed(c.get("returncode"), c.get("output", "")) or cmd in seen:
            continue
        seen.add(cmd)
        out.append(c)
        if len(out) == limit:
            break
    return out


def _with_probes(box: CheckSandbox, probe_dir: Path) -> None:
    if probe_dir.exists() and any(probe_dir.iterdir()):
        docker("cp", f"{probe_dir}/.", f"{box.container}:/tmp", check=False, timeout=120)


def verify_probes(image: str, env: dict, submission: str, candidates: list[dict], probe_dir: Path) -> list[dict]:
    """Re-run each failing probe on a fresh clone with exactly the patch, and on the base code, then classify."""
    results = []
    if not candidates:
        return results
    with CheckSandbox(image, env, submission) as patched, CheckSandbox(image, env, "") as base:
        _with_probes(patched, probe_dir)
        _with_probes(base, probe_dir)
        for c in candidates:
            code, out, secs = patched.sh(f"timeout 120 bash -c {shlex.quote(c['command'])}", timeout=120)
            bcode, bout, bsecs = base.sh(f"timeout 120 bash -c {shlex.quote(c['command'])}", timeout=120)
            reproduced = probe_failed(code, out)
            results.append({
                "command": c["command"][:4000], "exit": code, "output": out[-3000:], "seconds": round(secs + bsecs, 2),
                "reproduced": reproduced,
                "class": classify_failure(code, out, probe_failed(bcode, bout), bout) if reproduced else "not_reproduced",
                "base_exit": bcode, "base_failed": probe_failed(bcode, bout), "base_output": bout[-800:],
            })
    return results


def verified_failures(results: list[dict], limit: int = 3) -> list[dict]:
    return [r for r in results if r["class"] == "code_failure"][:limit]


# -- differential existing tests (X) ------------------------------------------------------------------------------
FAILING_TEST_RE = re.compile(r"^FAILED (\S+)|^ERROR (\S+::\S+)|^(?:FAIL|ERROR): (\S+ \([^)]+\))|^_{3,} (\S*test\w*) _{3,}",
                             re.MULTILINE)


def failing_tests(output: str) -> set[str]:
    return {next(g for g in m.groups() if g) for m in FAILING_TEST_RE.finditer(output)}


def differential_tests(image: str, env: dict, submission: str) -> dict:
    """Related existing tests on the patched and the base code. Regressions fail only with the patch."""
    start = time.time()
    with CheckSandbox(image, env, submission) as patched:
        tests = patched.related_tests(changed_files(submission))
        if not tests or not patched.prep.get("applied"):
            return {"applied": patched.prep.get("applied"), "tests": tests, "regressions": [], "seconds": time.time() - start,
                    "status": "no_patch_apply" if not patched.prep.get("applied") else "no_related_tests"}
        command = patched.test_runner(tests)
        pc = patched.run("existing_tests", command)
    with CheckSandbox(image, env, "") as base:
        bc = base.run("existing_tests", command)
    after, before = failing_tests(pc.output), failing_tests(bc.output)
    regressions = sorted(after - before)
    if not regressions and pc.exit_code not in (0, None) and bc.exit_code == 0 and not ENV_RE.search(pc.output):
        regressions = ["(test command fails only with the patch)"]
    return {"applied": True, "tests": tests, "command": command, "patched_exit": pc.exit_code, "base_exit": bc.exit_code,
            "patched_failing": sorted(after), "base_failing": sorted(before), "regressions": regressions,
            "patched_output": pc.output[-3000:], "seconds": time.time() - start,
            "status": "regression" if regressions else "clean"}
