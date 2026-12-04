import shutil

import pytest
from minisweagent.environments.local import LocalEnvironment
from minisweagent.exceptions import Submitted

from gate.agent import GatedAgent, GateDecision, SubmitPoint, pause_gate
from tests.fakes import AGENT_KWARGS, SUBMIT, ScriptedModel, strip_volatile

SCRIPT = [
    ["printf 'v1\\n' > a.txt", "printf 'diff v1\\n' > patch.txt"],
    [SUBMIT],
    ["printf 'v2\\n' > a.txt && printf 'diff v2\\n' > patch.txt"],
    [SUBMIT],
]


def reject_first(agent, submission, index, outputs):
    if len(agent.submissions) == 1:
        return GateDecision(False, "not yet: keep working")
    return GateDecision(True)


def make(tmp_path, gate, script=SCRIPT):
    return GatedAgent(ScriptedModel(script), LocalEnvironment(cwd=str(tmp_path)), gate=gate, **AGENT_KWARGS)


def test_no_gate_matches_upstream_submission(tmp_path):
    agent = make(tmp_path, None)
    info = agent.start("fix it")
    assert info["exit_status"] == "Submitted"
    assert info["submission"] == "diff v1\n"
    assert agent.messages[-1]["role"] == "exit"


def test_rejected_submission_becomes_tool_result_and_run_continues(tmp_path):
    agent = make(tmp_path, reject_first)
    info = agent.start("fix it")
    assert info["submission"] == "diff v2\n"
    gate_obs = [m for m in agent.messages if m.get("role") == "tool" and "not yet" in m["content"]]
    assert len(gate_obs) == 1 and gate_obs[0]["tool_call_id"] == "call_1_0"


def test_fork_at_first_submission_reproduces_uninterrupted_run(tmp_path):
    full_dir, prefix_dir, fork_dir = tmp_path / "full", tmp_path / "prefix", tmp_path / "fork"
    for d in (full_dir, prefix_dir):
        d.mkdir()
    full = make(full_dir, reject_first)
    full.start("fix it")

    prefix = make(prefix_dir, pause_gate)
    with pytest.raises(SubmitPoint) as point:
        prefix.start("fix it")
    state = prefix.export_state(point.value)
    shutil.copytree(prefix_dir, fork_dir)            # stands in for docker commit + run from the snapshot

    branch = make(fork_dir, reject_first)
    branch.import_state(state)
    assert (branch.n_calls, branch.cost) == (prefix.n_calls, prefix.cost)
    info = branch.resume_pending(state)

    assert info["submission"] == "diff v2\n"
    assert strip_volatile(branch.messages) == strip_volatile(full.messages)
    assert (fork_dir / "a.txt").read_text() == (full_dir / "a.txt").read_text()


def test_accepting_branch_returns_prefix_submission_without_new_calls(tmp_path):
    prefix = make(tmp_path, pause_gate)
    with pytest.raises(SubmitPoint) as point:
        prefix.start("fix it")
    state = prefix.export_state(point.value)
    branch = make(tmp_path, lambda *a: GateDecision(True))
    branch.import_state(state)
    info = branch.resume_pending(state)
    assert info["submission"] == "diff v1\n" and branch.n_calls == prefix.n_calls


def test_parallel_calls_after_submit_are_marked_not_executed(tmp_path):
    script = [["printf 'x\\n' > patch.txt"], ["echo before", SUBMIT, "touch should_not_exist"], [SUBMIT]]
    agent = make(tmp_path, reject_first, script)
    agent.start("fix it")
    step = [m for m in agent.messages if m.get("role") == "tool" and m["tool_call_id"].startswith("call_1_")]
    assert [m["tool_call_id"] for m in step] == ["call_1_0", "call_1_1", "call_1_2"]
    assert "before" in step[0]["content"] and "not yet" in step[1]["content"]
    assert step[2]["extra"]["exception_info"] == "action was not executed"
    assert not (tmp_path / "should_not_exist").exists()


def test_tampered_state_is_refused(tmp_path):
    prefix = make(tmp_path, pause_gate)
    with pytest.raises(SubmitPoint) as point:
        prefix.start("fix it")
    state = prefix.export_state(point.value)
    state["messages"][1]["content"] = "something else"
    with pytest.raises(RuntimeError):
        make(tmp_path, None).import_state(state)
