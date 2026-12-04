"""v4: judges, rules, tracer labels, item construction and the timing harness (JUDGE4.md)."""

import json
import os
import subprocess
import sys

import httpx
import pytest

from gate import speed
from gate.common import CODING_MODEL, PRICES

TRACER_DIR = speed.ROOT / "gate" / "tracer"


# -- LLM reply parsing --------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text, expected", [('{"probability": 0.8}', 0.8), ('```json\n{"probability": 1}\n```', 1.0),
                                            ('The answer: {"probability": 0.25}.', 0.25)])
def test_parse_probability_accepts_the_requested_json(text, expected):
    assert speed.parse_probability(text) == expected


@pytest.mark.parametrize("text", ["yes", '{"probability": 1.4}', '{"p": 0.3}', "", None, '{"probability": true}'])
def test_parse_probability_rejects_anything_else(text):
    with pytest.raises(ValueError):
        speed.parse_probability(text)


# -- judges over a mocked transport -------------------------------------------------------------------------------
def mock_client(payload, status=200):
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return httpx.Response(status, json=payload)
    return httpx.Client(transport=httpx.MockTransport(handler)), seen


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai")
    monkeypatch.setenv("TYPESAFE_API_KEY", "test-typesafe")


def test_every_judge_gets_the_same_evidence_and_question():
    bodies = {}
    for name in speed.JUDGES:
        url, body, _ = speed.Judge(name, client=httpx.Client()).request("EVIDENCE", "j1")
        bodies[name] = json.dumps(body)
    assert all("EVIDENCE" in b and json.dumps(speed.QUESTIONS["j1"])[1:-1] in b for b in bodies.values())
    assert '"reasoning_effort": "none"' in bodies["llm-none"] and '"reasoning_effort": "medium"' in bodies["llm-med"]
    assert CODING_MODEL in bodies["llm-med"]


def test_jev_and_decisions_answers_and_costs():
    client, seen = mock_client({"model": "jev-1.14.0", "answers": {"ready": {"noul": 0.7}},
                                "usage": {"input_tokens": 1000, "output_tokens": 20}})
    rec = speed.Judge("jev", client).ask("E", "ready")
    assert rec["value"] == 0.7 and rec["error"] is None and rec["attempts"] == 1 and rec["latency"] >= 0
    assert rec["cost"] == pytest.approx(1000 * PRICES["jev"]["input"]) and seen["url"] == speed.JEV_URL
    client, _ = mock_client({"model": "gpt-6-luna", "answers": [{"type": "predicate", "probability": 0.2}],
                             "usage": {"input_tokens": 1000, "input_tokens_details": {"cached_tokens": 400},
                                       "output_tokens": 3}})
    rec = speed.Judge("oai", client).ask("E", "j2")
    assert rec["value"] == 0.2 and rec["cached_tokens"] == 400
    assert rec["cost"] == pytest.approx(600 * 0.10e-6 + 400 * 0.01e-6)


def test_llm_answer_cost_counts_cached_and_reasoning_tokens_and_keeps_cost_on_a_bad_reply():
    usage = {"prompt_tokens": 2000, "prompt_tokens_details": {"cached_tokens": 1024}, "completion_tokens": 50,
             "completion_tokens_details": {"reasoning_tokens": 30}}
    client, _ = mock_client({"model": CODING_MODEL, "usage": usage,
                             "choices": [{"message": {"content": '{"probability": 0.9}'}}]})
    rec = speed.Judge("llm-med", client).ask("E", "ready")
    want = 976 * 0.75e-6 + 1024 * 0.075e-6 + 50 * 4.5e-6
    assert rec["value"] == 0.9 and rec["reasoning_tokens"] == 30 and rec["cost"] == pytest.approx(want)
    client, _ = mock_client({"model": CODING_MODEL, "usage": usage, "choices": [{"message": {"content": "maybe"}}]})
    bad = speed.Judge("llm-none", client).ask("E", "ready")
    assert bad["value"] is None and bad["error"].startswith("answer") and bad["cost"] == pytest.approx(want)


def test_a_failed_call_is_an_error_with_no_latency(monkeypatch):
    monkeypatch.setattr(speed.time, "sleep", lambda s: None)
    client, _ = mock_client({"error": "bad"}, status=400)
    rec = speed.Judge("oai", client).ask("E", "j1")
    assert rec["error"].startswith("call") and rec["latency"] is None and rec["cost"] == 0.0


# -- rule baselines -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("output, expected", [
    ("===== 3 passed in 0.12s =====", True), ("== 1 failed, 2 passed ==", True), ("Ran 12 tests in 0.3s\n\nOK", True),
    ("tests finished: 4 passed, in 0.1 seconds", True), ("collected 0 items\n== no tests ran ==", False),
    ("Ran 0 tests in 0.000s", False), ("hello world", False), ("tests finished: 0 passed, 1 failed", True)])
def test_rule_j1_reads_runner_summaries(output, expected):
    assert speed.rule_j1(output) is expected


def test_rule_j2_prefers_a_frame_in_a_changed_file_over_environment_patterns():
    changed = ["pkg/mod.py"]
    assert speed.rule_j2('File "/testbed/pkg/mod.py", line 3, in f\nModuleNotFoundError: x', changed)
    assert not speed.rule_j2("ModuleNotFoundError: No module named 'pytest'", changed)
    assert speed.rule_j2('File "/tmp/t.py", line 1\nAssertionError', changed)
    assert not speed.rule_j2("Traceback\nValueError: boom", changed)


def test_rule_j3_sees_truncation_and_timeouts():
    assert speed.rule_j3("<warning>\nThe output of your last command was too long.\n")
    assert speed.rule_j3("<exception>An error occurred while executing the command: Command 'x' timed out after 60 seconds</exception>")
    assert not speed.rule_j3("<returncode>0</returncode>\n<output>ok</output>")


# -- item selection and rendering ---------------------------------------------------------------------------------
def tool_messages(commands):
    msgs = []
    for i, (cmd, rc) in enumerate(commands):
        msgs.append({"role": "assistant", "extra": {"actions": [{"command": cmd, "tool_call_id": str(i)}]}})
        msgs.append({"role": "tool", "tool_call_id": str(i), "extra": {"returncode": rc, "raw_output": ""}})
    return msgs


def test_candidate_commands_keep_python_runs_once_and_skip_installs_isolation_and_submit():
    msgs = tool_messages([("python repro.py", 1), ("cat file.py", 0), ("python repro.py", 0),
                          ("pip install x && python a.py", 0), ("python -I x.py", 0), ("cd /testbed && pytest -q t.py", 0),
                          ("python tests/runtests.py admin", 1), ("echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT", 0),
                          ("./bin/test sympy/core", 0), ("mypython.sh", 0)])
    assert speed.candidate_commands(msgs) == ["python repro.py", "cd /testbed && pytest -q t.py",
                                              "python tests/runtests.py admin", "./bin/test sympy/core"]


def test_sampling_is_seeded_per_run_and_keeps_order():
    cmds = [f"python s{i}.py" for i in range(10)]
    a, b = speed.sample_commands(cmds, "u__r1", 4), speed.sample_commands(cmds, "u__r1", 4)
    assert a == b and len(a) == 4 and a == sorted(a, key=cmds.index)
    assert speed.sample_commands(cmds[:2], "u__r1", 4) == cmds[:2]


def test_render_matches_the_agent_template_including_truncation():
    short = speed.render({"output": "ok\n", "returncode": 0, "exception_info": ""})
    assert "<returncode>0</returncode>" in short and "ok" in short and speed.TRUNCATION_MARK not in short
    long = speed.render({"output": "x" * 12000, "returncode": 0, "exception_info": ""})
    assert speed.TRUNCATION_MARK in long and "2000 characters elided" in long


def record(shown_rc=1, traced_rc=1, timed=False, raw_len=10, test=True, changed=True, rendered="<output>x</output>"):
    return {"phase": "dev", "unit": "u__r1", "task": "u", "command": "python t.py", "changed": ["pkg/mod.py"],
            "shown": {"returncode": shown_rc, "rendered": rendered, "timed_out": timed, "raw_len": raw_len},
            "traced": {"returncode": traced_rc, "timed_out": False, "test": test, "changed": changed, "loaded": True}}


def test_narrow_items_take_labels_from_the_traced_run_and_drop_inconsistent_runs():
    items = {i["judgment"]: i for i in speed.narrow_items([record()])}
    assert items["j1"]["label"] is True and items["j2"]["label"] is True and items["j3"]["label"] is False
    assert "pkg/mod.py" in items["j1"]["evidence"] and "python t.py" in items["j1"]["evidence"]
    passing = {i["judgment"] for i in speed.narrow_items([record(shown_rc=0, traced_rc=0)])}
    assert passing == {"j1", "j3"}                                  # J2 only for failing commands
    flipped = {i["judgment"] for i in speed.narrow_items([record(shown_rc=0, traced_rc=1)])}
    assert flipped == {"j3"}                                        # runs disagree: J1 and J2 dropped
    timed = speed.narrow_items([record(timed=True)])
    assert [(i["judgment"], i["label"]) for i in timed] == [("j3", True)]
    assert speed.narrow_items([record(raw_len=10000)])[0]["label"] is True


# -- the tracer, run for real in a subprocess ---------------------------------------------------------------------
MOD = "X = 1\n\ndef f():\n    y = 2\n    return y\n"


def run_traced(tmp_path, code, changed_lines=None):
    root = tmp_path / "repo"
    (root / "pkg").mkdir(parents=True, exist_ok=True)
    (root / "tests").mkdir(exist_ok=True)
    (root / "pkg" / "__init__.py").write_text("")
    (root / "pkg" / "mod.py").write_text(MOD)
    (root / "tests" / "__init__.py").write_text("")
    (root / "tests" / "test_mod.py").write_text("from pkg.mod import f\n\ndef test_f():\n    assert f() == 2\n")
    (root / "tests" / "runner.py").write_text("def test_path():\n    return 0\n")
    (root / "helper.py").write_text("def test_like():\n    return 0\n")
    other = tmp_path / "elsewhere"
    other.mkdir(exist_ok=True)
    (other / "test_tmp.py").write_text("def test_tmp():\n    return 1\n")
    out = tmp_path / "trace"
    out.mkdir(exist_ok=True)
    for f in out.iterdir():
        f.unlink()
    config = out / "config.json"
    config.write_text(json.dumps({"root": str(root), "changed_lines": changed_lines or {"pkg/mod.py": [4]}}))
    env = {**os.environ, "PYTHONPATH": str(TRACER_DIR), "GATE_TRACE_CONFIG": str(config)}
    subprocess.run([sys.executable, "-c", "import gate_trace_boot\n" + code], cwd=root, env=env, check=True)
    return {p.name.split(".")[0] for p in out.iterdir() if p.name != "config.json"}


def test_tracer_marks_a_test_function_and_a_changed_line_in_a_function_body(tmp_path):
    assert run_traced(tmp_path, "import tests.test_mod as t; t.test_f()") == {"loaded", "test", "changed"}


def test_tracer_ignores_imports_and_test_named_helpers_outside_test_files(tmp_path):
    code = "import pkg.mod, helper, tests.runner; helper.test_like(); tests.runner.test_path()"
    assert run_traced(tmp_path, code) == {"loaded"}


def test_tracer_counts_temporary_test_files_outside_the_repository(tmp_path):
    code = f"import sys; sys.path.insert(0, {str(tmp_path / 'elsewhere')!r}); import test_tmp; test_tmp.test_tmp()"
    assert run_traced(tmp_path, code) == {"loaded", "test"}


def test_tracer_does_not_count_definitions_run_at_import_time(tmp_path):
    # line 1 (module level) and line 3 (the def statement) run at import; neither is inside a function body
    assert run_traced(tmp_path, "import pkg.mod", {"pkg/mod.py": [1, 3]}) == {"loaded"}
    assert run_traced(tmp_path, "import pkg.mod as m; m.f()", {"pkg/mod.py": [3]}) == {"loaded", "changed"}


def test_changed_lines_from_a_patch():
    patch = ("diff --git a/pkg/mod.py b/pkg/mod.py\n--- a/pkg/mod.py\n+++ b/pkg/mod.py\n@@ -2,4 +2,4 @@\n x\n"
             "-    y = 1\n+    y = 2\n     return y\n z\n@@ -20,3 +20,2 @@\n a\n-b\n c\n"
             "diff --git a/README.md b/README.md\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-a\n+b\n")
    assert speed.changed_lines(patch) == {"pkg/mod.py": [3, 21]}


@pytest.mark.parametrize("command, expected", [
    ("sed -n '1,9p' sphinx/domains/python.py", False), ("grep -R pytest src | head", False),
    ("cd /testbed && PYTHONPATH=src python -m pytest -q t.py", True), ("python3.9 x.py", True),
    ("/opt/conda/bin/python -c 'print(1)'", True), ("(cd x && pytest)", True), ("./bin/test sympy", True),
    ("for f in a b; do python $f; done", True), ("timeout 60 python -m pytest x", True),
    ("cat > t.py <<'EOF'\nprint(1)\nEOF\npython t.py", True), ("echo python is great", False)])
def test_command_filter_matches_interpreters_as_command_words_only(command, expected):
    assert bool(speed.PY_RE.search(command)) is expected


def test_tracer_counts_a_test_that_pytest_calls_from_a_file_with_any_name(tmp_path):
    hook = tmp_path / "fake" / "_pytest"
    hook.mkdir(parents=True)
    (hook / "__init__.py").write_text("")
    (hook / "python.py").write_text("def pytest_pyfunc_call(pyfuncitem=None):\n    return True\n")
    code = f"import sys; sys.path.insert(0, {str(tmp_path / 'fake')!r}); import _pytest.python as p; p.pytest_pyfunc_call()"
    assert run_traced(tmp_path, code) == {"loaded", "test"}
