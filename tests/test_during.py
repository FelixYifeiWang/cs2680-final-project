"""v5: per-step thinking level, the switching rule, the decision packet, and the separate v5 budget."""

import json

import pytest
from minisweagent.environments.local import LocalEnvironment

from gate import during
from gate.decide import Answer, DecisionError
from tests.fakes import AGENT_KWARGS, SUBMIT, ScriptedModel


class RecordingModel(ScriptedModel):
    """ScriptedModel that remembers the keyword arguments of every query."""

    def __init__(self, script, **kw):
        super().__init__(script, **kw)
        self.calls = []

    def query(self, messages, **kwargs):
        self.calls.append(kwargs)
        return super().query(messages, **kwargs)


def make_agent(tmp_path, script, policy, **extra):
    model = RecordingModel(script)
    agent = during.SteeredAgent(model, LocalEnvironment(cwd=str(tmp_path)), policy=policy, **{**AGENT_KWARGS, **extra})
    return agent, model


def tool_step(command, returncode, output, k=0, content="thinking"):
    """One assistant message with one action, and its tool result, in mini's tool-call format."""
    call_id = f"call_{k}"
    return [
        {"role": "assistant", "content": content, "tool_calls": [],
         "extra": {"actions": [{"command": command, "tool_call_id": call_id}]}},
        {"role": "tool", "tool_call_id": call_id, "content": output,
         "extra": {"returncode": returncode, "raw_output": output}},
    ]


START = [{"role": "system", "content": "sys"}, {"role": "user", "content": "Task: fix it"}]


# -- the rule ---------------------------------------------------------------------------------------------------
def test_rule_is_high_before_any_command():
    assert during.rule_effort(START) == "high"


def test_rule_is_low_after_a_routine_command():
    assert during.rule_effort(START + tool_step("ls -la src", 0, "a.py\nb.py")) == "low"


def test_rule_is_high_after_a_failing_command():
    assert during.rule_effort(START + tool_step("cat nope.py", 1, "cat: nope.py: No such file or directory")) == "high"


def test_rule_ignores_a_silent_nonzero_exit():
    assert during.rule_effort(START + tool_step("grep -rn foo src", 1, "")) == "low"


def test_rule_is_high_after_running_python():
    assert during.rule_effort(START + tool_step("python repro.py", 0, "ok")) == "high"


def test_rule_is_high_after_a_traceback_even_with_exit_zero():
    out = "Traceback (most recent call last):\n  File \"x.py\", line 1\nValueError: bad"
    assert during.rule_effort(START + tool_step("bash run.sh", 0, out)) == "high"


def test_rule_uses_only_the_latest_step():
    msgs = START + tool_step("python repro.py", 1, "Traceback (most recent call last):", k=0) \
        + tool_step("sed -n 1,20p a.py", 0, "def f(): pass", k=1)
    assert during.rule_effort(msgs) == "low"


# -- the packet -------------------------------------------------------------------------------------------------
def test_packet_has_issue_progress_commands_and_output_and_is_bounded():
    msgs = START + tool_step("ls", 0, "a.py", k=0) + tool_step("sed -i 's/a/b/' a.py", 0, "", k=1) \
        + tool_step("python repro.py", 1, "x" * 5000 + "\nValueError: boom", k=2, content="I will run the repro")
    packet = during.switch_packet(msgs, "Issue text " * 400, n_calls=3)
    assert packet.startswith("## Issue")
    assert "Model calls so far: 3" in packet and "Source files edited so far: yes" in packet
    assert "[1] python repro.py" in packet and "[0] sed -i" in packet
    assert "I will run the repro" in packet
    assert packet.rstrip().endswith("ValueError: boom")
    assert len(packet) < during.ISSUE_CHARS + during.OUTPUT_CHARS + 2000


def test_packet_before_any_command_says_so():
    packet = during.switch_packet(START, "Fix f().", n_calls=0)
    assert "No commands have been run yet." in packet


# -- the agent ---------------------------------------------------------------------------------------------------
SCRIPT = [["ls"], ["python3 -c 'import sys; print(\"Traceback (most recent call last):\")'"], ["echo hi"],
          ["printf 'diff\\n' > patch.txt"], [SUBMIT]]


def test_fixed_policy_sends_the_level_on_every_call(tmp_path):
    agent, model = make_agent(tmp_path, SCRIPT, during.Fixed("high"))
    info = agent.start("fix it")
    assert info["exit_status"] == "Submitted"
    assert [c["reasoning_effort"] for c in model.calls] == ["high"] * 5
    assert agent.efforts == ["high"] * 5
    stamped = [m["extra"]["reasoning_effort"] for m in agent.messages if m.get("role") == "assistant"]
    assert stamped == ["high"] * 5


def test_rule_policy_switches_within_a_run(tmp_path):
    agent, _ = make_agent(tmp_path, SCRIPT, during.Rule())
    agent.start("fix it")
    # start -> high; after ls -> low; after python with traceback -> high; after echo -> low; after printf -> low
    assert agent.efforts == ["high", "low", "high", "low", "low"]


class FakeAsk:
    def __init__(self, values):
        self.values = list(values)
        self.packets = []

    def probability(self, packet, name, instructions):
        self.packets.append(packet)
        value = self.values.pop(0)
        if isinstance(value, Exception):
            raise value
        return Answer(value, latency=0.05, model="fake-1", input_tokens=500, cost=0.0001)


def test_model_switch_uses_the_threshold_and_records_each_call(tmp_path):
    provider = FakeAsk([0.9, 0.2, 0.5, 0.49, 0.7])
    agent, _ = make_agent(tmp_path, SCRIPT, during.ModelSwitch(provider, tau=0.5, name="fake"))
    agent.start("fix it")
    assert agent.efforts == ["high", "low", "high", "low", "high"]
    assert len(agent.decisions) == 5
    assert all(d["provider"] == "fake" and d["cost"] == 0.0001 for d in agent.decisions)
    assert agent.decisions[0]["p"] == 0.9 and "## Issue" in provider.packets[0]


def test_model_switch_falls_back_to_the_rule_on_error(tmp_path):
    provider = FakeAsk([DecisionError("down"), 0.1, 0.1, 0.1, 0.1])
    agent, _ = make_agent(tmp_path, SCRIPT, during.ModelSwitch(provider, tau=0.5, name="fake"))
    agent.start("fix it")
    assert agent.efforts[0] == "high"                      # the rule's choice at the start
    assert agent.decisions[0]["fallback"] == "rule" and "down" in agent.decisions[0]["error"]


def test_limits_still_apply(tmp_path):
    agent, _ = make_agent(tmp_path, [["ls"]], during.Fixed("low"), step_limit=3)
    info = agent.start("fix it")
    assert info["exit_status"] == "LimitsExceeded"
    assert len(agent.efforts) == 3


def test_usage_by_effort_splits_tokens(tmp_path):
    agent, _ = make_agent(tmp_path, SCRIPT, during.Rule())
    agent.start("fix it")
    by = during.usage_by_effort(agent.messages)
    assert by["high"]["calls"] == 2 and by["low"]["calls"] == 3
    assert by["high"]["prompt"] == 200


# -- grading and budget --------------------------------------------------------------------------------------------
def test_evaluate_grades_v5_run_records():
    from gate.evaluate import needed
    recs = [{"kind": "run", "task": "t1", "final_sha": "abc"}, {"kind": "run", "task": "t2", "final_sha": ""}]
    assert needed(recs) == {("t1", "abc")}


def test_v5_spend_sums_only_v5_ledgers(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    for name, cost in (("v5-dev", 1.5), ("v5-smoke", 0.25), ("dev", 9.0)):
        (raw / name).mkdir(parents=True)
        (raw / name / "ledger.jsonl").write_text(json.dumps({"kind": "run", "api_cost": cost}) + "\n")
    monkeypatch.setattr(during, "RESULTS", tmp_path)
    assert during.v5_spent() == pytest.approx(1.75)


def test_arms_map_to_policies():
    providers = {"jev": FakeAsk([]), "oai": FakeAsk([])}
    assert during.make_policy("L", providers).level == "low"
    assert during.make_policy("H", providers).level == "high"
    assert during.make_policy("M", providers).level == "medium"
    assert isinstance(during.make_policy("RS", providers), during.Rule)
    assert during.make_policy("JS", providers).provider is providers["jev"]
    assert during.make_policy("OS", providers).provider is providers["oai"]
    with pytest.raises(ValueError):
        during.make_policy("X", providers)


# -- read more (screen) ------------------------------------------------------------------------------------------------
LONG_WITH_ERROR = "a\n" * 3000 + "  File \"x.py\", line 3\nValueError: hidden boom\n" + "b\n" * 3000
LONG_PLAIN = "a\n" * 3000 + "plain middle line\n" + "b\n" * 3000


def test_excerpt_takes_error_lines_with_context_from_the_hidden_middle():
    excerpt = during.middle_excerpt(LONG_WITH_ERROR)
    assert "ValueError: hidden boom" in excerpt and "File \"x.py\", line 3" in excerpt
    assert len(excerpt) <= during.EXCERPT_CHARS + 300


def test_excerpt_without_error_lines_takes_the_start_of_the_middle():
    excerpt = during.middle_excerpt(LONG_PLAIN)
    assert "a\n" in excerpt and len(excerpt) <= during.EXCERPT_CHARS + 300


def test_rule_reader_expands_only_when_the_middle_has_error_lines():
    reader = during.RuleReader()
    assert reader(None, "pytest", LONG_WITH_ERROR)[0]
    assert reader(None, "cat big.txt", LONG_PLAIN)[0] == ""


def test_reader_appends_the_excerpt_to_the_tool_result(tmp_path):
    (tmp_path / "big.txt").write_text(LONG_WITH_ERROR)
    script = [["cat big.txt"], ["printf 'diff\\n' > patch.txt"], [SUBMIT]]
    agent = during.SteeredAgent(RecordingModel(script), LocalEnvironment(cwd=str(tmp_path)), policy=during.Fixed("medium"),
                                reader=during.RuleReader(), **AGENT_KWARGS)
    agent.start("fix it")
    tool = [m for m in agent.messages if m.get("role") == "tool"][0]
    assert "<elided_excerpt>" in tool["content"] and "hidden boom" in tool["content"]
    assert agent.reads[0]["expanded"] is True and agent.reads[0]["by"] == "rule"


def test_model_reader_follows_the_threshold_and_falls_back_to_the_rule(tmp_path):
    reader = during.ModelReader(FakeAsk([0.2, DecisionError("down")]), tau=0.5, name="fake")
    excerpt, record = reader(None, "cat big.txt", LONG_WITH_ERROR)
    assert excerpt == "" and record["p"] == 0.2
    excerpt, record = reader(None, "cat big.txt", LONG_WITH_ERROR)
    assert excerpt and record["fallback"] == "rule"


def test_short_outputs_never_reach_the_reader(tmp_path):
    called = []
    script = [["echo short"], ["printf 'diff\\n' > patch.txt"], [SUBMIT]]
    agent = during.SteeredAgent(RecordingModel(script), LocalEnvironment(cwd=str(tmp_path)), policy=during.Fixed("medium"),
                                reader=lambda *a: called.append(a) or ("", {}), **AGENT_KWARGS)
    agent.start("fix it")
    assert called == []


def test_read_arms_hold_thinking_at_medium():
    providers = {"jev": FakeAsk([]), "oai": FakeAsk([])}
    for arm in ("RX", "JX", "OX"):
        assert during.make_policy(arm, providers).level == "medium"
    assert isinstance(during.make_reader("RX", providers), during.RuleReader)
    assert during.make_reader("OX", providers).provider is providers["oai"]
    assert during.make_reader("RS", providers) is None


def test_threshold_variants_use_only_the_allowed_moves():
    providers = {"jev": FakeAsk([]), "oai": FakeAsk([])}
    assert during.make_policy("JS7", providers).tau == 0.7
    assert during.make_policy("OS3", providers).tau == 0.3
    assert during.make_policy("JS", providers).tau == 0.5
    assert during.make_policy("JS7", providers).provider is providers["jev"]
