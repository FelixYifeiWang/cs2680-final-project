"""The three candidate checks, the deterministic rule that C uses to pick one, and trajectory facts.

Checks never touch the agent's container: they run in a throwaway container started from a commit of it, against
exactly the submitted patch. Discovery and commands use only the repository tree, the submitted patch and the
agent's own trajectory. No dataset field, harness spec, test list or test patch is read here.
"""

from __future__ import annotations

import re
import shlex
import subprocess
import time
import uuid
from dataclasses import asdict, dataclass

from gate.agent import docker

CHECK_TIMEOUT = 180
OUTPUT_TAIL = 3000
CHECK_NAMES = ("existing_tests", "repro_rerun", "patch_static")
DESCRIPTIONS = {
    "existing_tests": "Run up to two existing repository test files related to the changed modules "
                      "and report which tests pass or fail.",
    "repro_rerun": "Rerun the agent's own latest reproduction command on the submitted patch and report its output.",
    "patch_static": "Check that the patch applies to a clean tree, that changed Python files compile, "
                    "and flag empty patches or edits to test files.",
}

TEST_RE = re.compile(r"(\bpytest\b|py\.test|runtests\.py|\bbin/test\b|-m\s+unittest|\btox\b|manage\.py\s+test)")
TEST_PATH_RE = re.compile(r"(^|/)(tests?|testing)/|(^|/)test_[^/]*\.py$|_tests?\.py$|(^|/)conftest\.py$")
SCRIPT_NAME_RE = re.compile(r"(^|/)(repro\w*|reproduce\w*|test_\w*|debug\w*|check\w*|verify\w*)\.py$|^/tmp/")
REPRO_RE = re.compile(r"\bpython3?\s+(?:-[A-Za-z]\s+)*([\w./-]+\.py)\b|\bpython3?\s+-c\b|\bpython3?\s+-\s*<<")
WRITE_TARGET_RE = re.compile(r"(?:>|\btee\s+(?:-a\s+)?)\s*([\w./-]+)")
EDIT_RE = re.compile(r"\bsed\s+-i|\bperl\s+-\w*i|\bgit\s+apply\b|\bpatch\s+-|\bapply_patch\b|\bed\s+-s\b")
INLINE_PY_RE = re.compile(r"\bpython3?\s+(?:-\s*<<|-c\b)")
WRITE_OPS_RE = re.compile(r"write_text\(|write_bytes\(|\.write\(|open\([^)]*,\s*['\"](?:w|a|r\+)|os\.(?:remove|rename|replace)\("
                          r"|shutil\.(?:copy|move)")


# -- trajectory facts -------------------------------------------------------------------------------------------
def commands_with_results(messages: list[dict]) -> list[dict]:
    """Every command the agent ran, in order, with its return code and output (from the tool results)."""
    results = {m.get("tool_call_id"): m for m in messages if m.get("role") == "tool"}
    commands = []
    for m in messages:
        if m.get("role") != "assistant":
            continue
        for action in (m.get("extra") or {}).get("actions", []):
            result = results.get(action.get("tool_call_id"), {})
            extra = result.get("extra") or {}
            commands.append({"command": action["command"], "returncode": extra.get("returncode"),
                             "output": extra.get("raw_output") or ""})
    return commands


def is_test_command(command: str) -> bool:
    return bool(TEST_RE.search(command))


def is_source_edit(command: str) -> bool:
    """Heuristic: the command writes a file other than patch.txt, /dev/null or a scratch/repro script."""
    if "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" in command:
        return False
    if EDIT_RE.search(command) or _inline_python_edit(command):
        return True
    for target in WRITE_TARGET_RE.findall(command.replace("2>&1", "").replace(">&2", "")):
        if target in ("/dev/null", "patch.txt") or target.startswith("&") or SCRIPT_NAME_RE.search(target):
            continue
        if re.search(r"\.\w+$", target):
            return True
    return False


def _inline_python_edit(command: str) -> bool:
    """An inline Python script (python - <<, python -c) edits source only if it writes, and not only to scratch files."""
    if not INLINE_PY_RE.search(command) or not WRITE_OPS_RE.search(command):
        return False
    targets = re.findall(r"(?:open|Path)\(\s*['\"]([^'\"]+)['\"]", command)
    return not (targets and all(SCRIPT_NAME_RE.search(t) or t == "patch.txt" for t in targets))


def repro_command(command: str) -> bool:
    if is_test_command(command) or "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" in command:
        return False
    match = REPRO_RE.search(command)
    if not match:
        return False
    script = match.group(1)
    return not (script and (TEST_PATH_RE.search(script) or script.endswith("setup.py")))


def trajectory_facts(messages: list[dict]) -> dict:
    commands = commands_with_results(messages)
    last_edit = max((i for i, c in enumerate(commands) if is_source_edit(c["command"])), default=-1)
    tests = [i for i, c in enumerate(commands) if is_test_command(c["command"])]
    repros = [i for i, c in enumerate(commands) if repro_command(c["command"])]
    latest_evidence = max(tests + repros, default=None)
    return {
        "commands": commands,
        "last_edit": last_edit,
        # >= : a command that edits and then runs (sed -i ... && pytest) is evidence after its own edit
        "tests_after_last_edit": any(i >= last_edit for i in tests),
        "repro_after_last_edit": any(i >= last_edit for i in repros),
        "repro_command": commands[repros[-1]]["command"] if repros else None,
        "latest_evidence": commands[latest_evidence] if latest_evidence is not None else None,
    }


def changed_files(patch: str) -> list[str]:
    files = []
    for line in patch.splitlines():
        match = re.match(r"^diff --git a/(\S+) b/(\S+)", line)
        if match and match.group(2) not in files:
            files.append(match.group(2))
    return files


def created_files(patch: str) -> list[str]:
    created, previous = [], ""
    for line in patch.splitlines():
        if line.startswith("+++ b/") and previous.startswith("--- /dev/null"):
            created.append(line[6:].strip())
        previous = line
    return created


# -- the rule ---------------------------------------------------------------------------------------------------
def rule_choice(facts: dict, available: list[str]) -> str:
    """C's rule, fixed before any run: fill the most important missing evidence first."""
    if "existing_tests" in available and not facts["tests_after_last_edit"]:
        return "existing_tests"
    if "repro_rerun" in available and not facts["repro_after_last_edit"]:
        return "repro_rerun"
    if "existing_tests" in available:
        return "existing_tests"
    return "patch_static"


# -- the sandbox ------------------------------------------------------------------------------------------------
@dataclass
class CheckResult:
    name: str
    command: str
    exit_code: int | None
    seconds: float
    output: str

    def as_dict(self) -> dict:
        return asdict(self)


DISCOVER = r"""
cd /testbed
mod="$1"; dotted="$2"
git ls-files '*.py' | grep -E '(^|/)(tests?|testing)/|(^|/)test_[^/]*\.py$|_tests?\.py$' > /tmp/gate_testfiles || true
grep -E "(^|/)(test_${mod}\.py|${mod}_tests?\.py)$|(^|/)tests?/(.*/)?${mod}(/|\.py$)" /tmp/gate_testfiles | awk '{print length, $0}' | sort -n | cut -d' ' -f2- | sed 's/^/name /'
if [ -n "$dotted" ]; then
  tr '\n' '\0' < /tmp/gate_testfiles | xargs -0 -r grep -l -E "(import|from) ${dotted}([ .]|$)" 2>/dev/null \
    | awk '{print length, $0}' | sort -n | cut -d' ' -f2- | sed 's/^/import /'
fi
"""


class CheckSandbox:
    """A throwaway container from an image, holding exactly the submitted patch on a clean tree."""

    def __init__(self, image: str, env: dict[str, str], submission: str):
        self.image, self.env, self.submission = image, env, submission
        self.container = None
        self.prep: dict = {}

    def __enter__(self):
        name = f"gate-check-{uuid.uuid4().hex[:8]}"
        self.container = docker("run", "-d", "--rm", "--name", name, "-w", "/testbed", self.image,
                                "sleep", "1200").strip()
        self.prep = self._apply_submission()
        return self

    def __exit__(self, *exc):
        if self.container:
            docker("rm", "-f", self.container, check=False)

    def sh(self, script: str, timeout: int = CHECK_TIMEOUT, input: str | None = None) -> tuple[int, str, float]:
        args = ["exec", "-i", "-w", "/testbed"]
        for key, value in self.env.items():
            args += ["-e", f"{key}={value}"]
        start = time.time()
        try:
            result = subprocess.run(["docker", *args, self.container, "bash", "-c", script], input=input,
                                    capture_output=True, text=True, errors="replace", timeout=timeout + 20)
            code, out = result.returncode, result.stdout + result.stderr
        except subprocess.TimeoutExpired as e:
            code, out = 124, (e.stdout or "") if isinstance(e.stdout, str) else ""
        return code, out, time.time() - start

    def _apply_submission(self) -> dict:
        removals = " ".join(shlex.quote(f) for f in created_files(self.submission))
        script = ("cat > /tmp/gate_patch.diff && git checkout -q -- . "
                  + (f"&& rm -f {removals} " if removals else "")
                  + "&& if [ -s /tmp/gate_patch.diff ]; then git apply --whitespace=nowarn /tmp/gate_patch.diff; fi")
        code, out, seconds = self.sh(script, timeout=60, input=self.submission)
        return {"applied": code == 0, "apply_output": out[-1000:], "seconds": seconds}

    # -- discovery ------------------------------------------------------------------------------------------
    def related_tests(self, files: list[str], limit: int = 2) -> list[str]:
        ranked_name, ranked_import = [], []
        for path in files:
            if not path.endswith(".py") or TEST_PATH_RE.search(path):
                continue
            parts = path[:-3].split("/")
            if parts[0] in ("src", "lib"):
                parts = parts[1:]
            mod = parts[-1] if parts[-1] != "__init__" else (parts[-2] if len(parts) > 1 else "")
            dotted = ".".join(p for p in parts if p != "__init__")
            if not mod:
                continue
            code, out, _ = self.sh(f"bash -s -- {shlex.quote(mod)} {shlex.quote(dotted)}", timeout=60, input=DISCOVER)
            for line in out.splitlines():
                kind, _, test = line.partition(" ")
                bucket = ranked_name if kind == "name" else ranked_import if kind == "import" else None
                if bucket is not None and test and test not in bucket:
                    bucket.append(test)
        ordered = []
        for test in ranked_name + ranked_import:
            if test not in ordered:
                ordered.append(test)
        return ordered[:limit]

    def test_runner(self, tests: list[str]) -> str:
        code, out, _ = self.sh("test -f tests/runtests.py && echo django; test -x bin/test && echo sympy", timeout=30)
        quoted = " ".join(shlex.quote(t) for t in tests)
        if "django" in out:
            labels = " ".join(shlex.quote(t[len("tests/"):-3].replace("/", "."))
                              for t in tests if t.startswith("tests/"))
            return f"python tests/runtests.py --verbosity 1 --parallel 1 {labels}"
        if "sympy" in out:
            return f"python bin/test {quoted}"
        return f"python -m pytest -q -p no:cacheprovider {quoted}"

    def options(self, facts: dict) -> dict[str, str]:
        """Available checks and their commands, in the fixed menu order."""
        available = {}
        tests = self.related_tests(changed_files(self.submission))
        if tests and self.prep.get("applied"):
            available["existing_tests"] = self.test_runner(tests)
        if facts.get("repro_command") and self.prep.get("applied"):
            available["repro_rerun"] = facts["repro_command"]
        available["patch_static"] = "patch_static"
        return available

    # -- running a check -----------------------------------------------------------------------------------
    def run(self, name: str, command: str) -> CheckResult:
        if name == "patch_static":
            return self._patch_static()
        code, out, seconds = self.sh(f"timeout {CHECK_TIMEOUT} bash -c {shlex.quote(command)}")
        return CheckResult(name, command, code, round(seconds, 2), out[-OUTPUT_TAIL:])

    def _patch_static(self) -> CheckResult:
        start = time.time()
        files = changed_files(self.submission)
        lines = [f"patch applies to a clean tree: {'yes' if self.prep.get('applied') else 'NO'}"]
        if not self.prep.get("applied"):
            lines.append(self.prep.get("apply_output", "")[-800:])
        if not self.submission.strip():
            lines.append("the patch is EMPTY")
        lines.append(f"files changed: {len(files)}")
        for path in files:
            flag = " (test file)" if TEST_PATH_RE.search(path) else "" if path.endswith(".py") else " (not Python)"
            lines.append(f"  {path}{flag}")
        py = [f for f in files if f.endswith(".py")]
        code = 0
        if self.prep.get("applied") and py:
            code, out, _ = self.sh("python -m py_compile " + " ".join(shlex.quote(f) for f in py) + " && echo compile ok",
                                   timeout=60)
            lines.append(out.strip()[-1500:] or "compile ok")
        exit_code = 0 if self.prep.get("applied") and self.submission.strip() and code == 0 else 1
        return CheckResult("patch_static", "git apply --check; python -m py_compile <changed files>", exit_code,
                           round(time.time() - start, 2), "\n".join(lines)[-OUTPUT_TAIL:])
