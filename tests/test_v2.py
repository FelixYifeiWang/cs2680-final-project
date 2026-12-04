import json
import time
from types import SimpleNamespace

import pytest
from minisweagent.environments.local import LocalEnvironment
from minisweagent.exceptions import FormatError

from gate import review, run2
from gate.decide import REJECT_MESSAGE
from tests.fakes import ScriptedModel

VERDICT = {"done": False, "feedback": "f() still returns None for empty input",
           "checklist": [{"requirement": "empty input returns 0", "met": False, "evidence": "python /tmp/p.py -> None"},
                         {"requirement": "docs", "met": True, "evidence": "ok"}]}


# -- critic -------------------------------------------------------------------------------------------------------
def test_parse_verdict_accepts_json_inside_text_and_rejects_bad_shapes():
    assert review.parse_verdict("Here:\n" + json.dumps(VERDICT))["done"] is False
    assert review.parse_verdict('{"done": "no"}') is None
    assert review.parse_verdict("no json") is None and review.parse_verdict(None) is None


def test_feedback_detail_lists_unmet_requirements_and_feedback():
    detail = review.feedback_detail(VERDICT)
    assert "empty input returns 0" in detail and "docs" not in detail and "still returns None" in detail
    assert review.FEEDBACK_TEMPLATE.format(detail=detail).startswith("A strict verification pass")


class VerdictModel(ScriptedModel):
    """One bash call, then a final reply with the JSON verdict and no tool call."""

    def query(self, messages, **kwargs):
        if sum(1 for m in messages if m.get("role") == "assistant") == 0:
            return super().query(messages)
        raise FormatError({"role": "user", "content": "no tool calls",
                           "extra": {"interrupt_type": "FormatError", "cost": 0.02,
                                     "response": {"choices": [{"message": {"content": json.dumps(VERDICT)}}]}}})


def test_critic_ends_on_json_verdict_without_tool_call(tmp_path):
    critic = review.CriticAgent(VerdictModel([["echo probing"]]), LocalEnvironment(cwd=str(tmp_path)),
                                system_template=review.CRITIC_SYSTEM, instance_template=review.CRITIC_USER,
                                step_limit=10, cost_limit=1.0)
    info = critic.run(task="the issue", changes="diff")
    assert info["exit_status"] == "Verdict" and info["verdict"]["done"] is False
    assert critic.cost == pytest.approx(0.01 + 0.02)
    assert "the issue" in critic.messages[1]["content"] and "diff" in critic.messages[1]["content"]


def test_critic_prompt_is_the_published_task_first_changes_design():
    assert review.CRITIC_SYSTEM.startswith("You are a CRITIC auditing an agent’s completed work - INDEPENDENTLY")
    assert "Work in THREE steps:" in review.CRITIC_SYSTEM and "NEVER MUTATE THE DELIVERABLE" in review.CRITIC_SYSTEM
    assert "never hunt for hidden grading tests" in review.CRITIC_SYSTEM


# -- probes -------------------------------------------------------------------------------------------------------
REPO_CRASH = 'Traceback (most recent call last):\n  File "/testbed/pkg/mod.py", line 9, in f\nKeyError: 3'


@pytest.mark.parametrize("code,output,base_failed,base_output,expected", [
    (1, 'Traceback (most recent call last):\n  File "/tmp/p.py", line 3\nAssertionError: expected 0', True, "", "code_failure"),
    (1, REPO_CRASH, False, "ok", "code_failure"),                       # crash appears only with the patch
    (1, REPO_CRASH, True, REPO_CRASH, "ambiguous"),                     # same crash on base: bug or probe misuse
    (1, 'Traceback (most recent call last):\n  File "/tmp/p.py", line 1\nNameError: name x is not defined', True, "", "broken_probe"),
    (1, "ModuleNotFoundError: No module named 'hypothesis'", True, "", "env"),
    (1, "/opt/env/bin/python: No module named pytest", True, "", "env"),
    (1, 'File "/testbed/django/db/backends/sqlite3/base.py", line 173\ndjango.core.exceptions.ImproperlyConfigured: '
        "settings.DATABASES is improperly configured.", True, "", "env"),
    (124, "", None, "", "env"),
    (1, "FAILED tests/test_mod.py::test_a - assert 1 == 2", True, "", "code_failure"),
])
def test_failure_classes(code, output, base_failed, base_output, expected):
    assert review.classify_failure(code, output, base_failed, base_output) == expected


def test_failing_candidates_keep_only_failed_python_runs_latest_first():
    commands = [{"command": "cat a.py", "returncode": 1, "output": "x"},
                {"command": "python /tmp/p1.py", "returncode": 1, "output": "AssertionError"},
                {"command": "python /tmp/p2.py", "returncode": 0, "output": "ok"},
                {"command": "python /tmp/p1.py", "returncode": 1, "output": "AssertionError"},
                {"command": "python -m pytest -q t.py", "returncode": 1, "output": "1 failed"}]
    out = review.failing_candidates(commands)
    assert [c["command"] for c in out] == ["python -m pytest -q t.py", "python /tmp/p1.py"]


def test_failing_test_parsing_for_pytest_and_django():
    out = "FAILED tests/test_a.py::test_x - AssertionError\nFAIL: test_y (app.tests.T)\nERROR: test_z (app.tests.T)\n"
    assert review.failing_tests(out) == {"tests/test_a.py::test_x", "test_y (app.tests.T)", "test_z (app.tests.T)"}
    sympy = ("________ sympy/core/tests/test_args.py:test_sympy__codegen__ast__String ________\nTraceback\n"
             "_____ sympy/core/tests/test_args.py:test_sympy__codegen__ast__QuotedString _____\n")
    assert review.failing_tests(sympy) == {"sympy/core/tests/test_args.py:test_sympy__codegen__ast__String",
                                           "sympy/core/tests/test_args.py:test_sympy__codegen__ast__QuotedString"}


# -- gates --------------------------------------------------------------------------------------------------------
def agent():
    return SimpleNamespace(gate_events=[])


def test_k_returns_published_feedback_and_k0_returns_the_generic_rejection():
    ev = {"objection": True, "critic_verdict": VERDICT}
    k = run2.make_gate("K", ev, None)(agent(), "patch", 0, [])
    assert not k.accept and k.message.startswith("A strict verification pass") and "empty input" in k.message
    k0 = run2.make_gate("K0", ev, None)(agent(), "patch", 0, [])
    assert not k0.accept and k0.message == REJECT_MESSAGE


def test_e2_returns_only_verified_failures_with_probe_source(tmp_path):
    (tmp_path / "p.py").write_text("assert f([]) == 0\n")
    ev = {"objection": True, "verified": [{"command": "python /tmp/p.py", "exit": 1, "output": "AssertionError"}]}
    decision = run2.make_gate("E2", ev, tmp_path)(agent(), "patch", 0, [])
    assert not decision.accept and "assert f([]) == 0" in decision.message and "clean copy" in decision.message
    assert run2.make_gate("E2", {"objection": True, "verified": []}, tmp_path)(agent(), "p", 0, []).accept


def test_gates_are_single_pass_and_accept_without_evidence():
    a = agent()
    gate = run2.make_gate("K", {"objection": True, "critic_verdict": VERDICT}, None)
    assert not gate(a, "p", 0, []).accept and gate(a, "p", 0, []).accept
    assert run2.make_gate("K", {"objection": False}, None)(agent(), "p", 0, []).accept
    x = {"x": {"regressions": ["t::a"], "command": "pytest t.py", "patched_exit": 1, "patched_output": "1 failed"}}
    assert not run2.make_gate("X", x, None)(agent(), "p", 0, []).accept


def test_evidence_is_charged_only_to_configurations_that_use_it():
    ev = {"critic_cost": 0.05, "critic_seconds": 100.0, "verify_seconds": 20.0, "x_seconds": 30.0}
    assert run2.charged("K", ev) == (0.05, 100.0) and run2.charged("E2", ev) == (0.05, 120.0)
    assert run2.charged("F", ev) == (0.05, 120.0) and run2.charged("X", ev) == (0.0, 30.0)
    assert run2.charged("R", ev) == (0.0, 0.0)


def test_global_spend_cap_sums_every_phase(tmp_path, monkeypatch):
    for phase, costs in (("a", [10.0, 20.0]), ("b", [55.0])):
        d = tmp_path / phase
        d.mkdir()
        (d / "ledger.jsonl").write_text("\n".join(json.dumps({"api_cost": c}) for c in costs) + "\n")
    assert run2.total_spend(tmp_path) == 85.0
    monkeypatch.setattr(run2, "total_spend", lambda root=None: 85.0)
    assert run2.over_cap(SimpleNamespace(spent=lambda: 1.0, cap=30.0))


def test_rk_always_returns_once_with_feedback_only_when_the_critic_objects():
    with_obj = run2.make_gate("RK", {"objection": True, "critic_verdict": VERDICT}, None)
    a = agent()
    first = with_obj(a, "p", 0, [])
    assert not first.accept and first.message.startswith("A strict verification pass") and with_obj(a, "p", 0, []).accept
    no_obj = run2.make_gate("RK", {"objection": False}, None)(agent(), "p", 0, [])
    assert not no_obj.accept and no_obj.message == REJECT_MESSAGE
    assert run2.charged("RK", {"critic_cost": 0.05, "critic_seconds": 9.0}) == (0.05, 9.0)


def test_r2_rejects_twice_then_accepts():
    a, gate = agent(), run2.make_gate("R2", {}, None)
    assert [gate(a, "p", 0, []).accept for _ in range(3)] == [False, False, True]
    assert run2.charged("R2", {"critic_cost": 0.05}) == (0.0, 0.0) and run2.charged("FR", {"critic_cost": 0.05}) == (0.0, 0.0)
