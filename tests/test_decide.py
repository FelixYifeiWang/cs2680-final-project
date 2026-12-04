import contextlib
import json
from types import SimpleNamespace

import httpx
import pytest

from gate import decide
from gate.decide import Answer, PolicyGate, build_packet

FACTS = {
    "commands": [{"command": "sed -i 's/a/b/' pkg/mod.py", "returncode": 0, "output": ""},
                 {"command": "python reproduce.py", "returncode": 0, "output": "fixed"}],
    "tests_after_last_edit": False, "repro_after_last_edit": True,
    "repro_command": "python reproduce.py", "latest_evidence": {"command": "python reproduce.py", "returncode": 0,
                                                               "output": "fixed"},
}
PATCH = "diff --git a/pkg/mod.py b/pkg/mod.py\n--- a/pkg/mod.py\n+++ b/pkg/mod.py\n@@ -1 +1 @@\n-a\n+b\n"


def test_packet_is_deterministic_and_holds_only_agent_evidence():
    a = build_packet("The issue text", PATCH, FACTS, 12)
    assert a == build_packet("The issue text", PATCH, FACTS, 12)
    assert "1 file(s), +1 -1" in a and "None was run." in a and "[0] python reproduce.py" in a
    with_check = build_packet("The issue text", PATCH, FACTS, 12,
                              {"name": "patch_static", "command": "x", "exit_code": 0, "seconds": 2.0, "output": "ok"})
    assert "Check: patch_static" in with_check and with_check.startswith(a.split("## Extra check")[0])


def test_packet_truncates_long_fields():
    packet = build_packet("x" * 10000, PATCH + "+" * 20000, FACTS, 1)
    assert len(packet) < 16000 and "more characters" in packet


def mock_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_jev_provider_parses_noul_and_choice(monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "test-key")
    seen = []

    def handler(request):
        body = json.loads(request.content)
        seen.append(body)
        name, q = next(iter(body["questions"].items()))
        answer = {"type": "noul", "noul": 0.31} if q["type"] == "noul" else \
            {"type": "choice", "choice": "repro_rerun", "confidence": 0.4,
             "probabilities": {"existing_tests": 0.3, "repro_rerun": 0.6, "patch_static": 0.1}}
        return httpx.Response(200, json={"model": "jev-1.14.0", "answers": {name: answer},
                                         "usage": {"input_tokens": 1000, "output_tokens": 5}})

    jev = decide.JevProvider(client=mock_client(handler))
    ready = jev.ready("packet")
    assert ready.value == 0.31 and ready.model == "jev-1.14.0" and ready.cost == pytest.approx(1000 * 0.042e-6)
    choice = jev.choose("packet", {"existing_tests": "a", "repro_rerun": "b", "patch_static": "c"})
    assert choice.value == "repro_rerun" and choice.probabilities["repro_rerun"] == 0.6
    assert seen[0]["questions"]["ready"]["instructions"] == decide.READY_QUESTION
    assert list(seen[1]["questions"]["check"]["criteria"]) == ["existing_tests", "repro_rerun", "patch_static"]


def test_openai_provider_parses_predicate_choice_and_refusal(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    def handler(request):
        q = json.loads(request.content)["questions"][0]
        if q["type"] == "predicate":
            answer = {"type": "predicate", "name": "ready", "probability": 0.72}
        elif q["choices"][0]["value"] == "refuse_me":
            answer = {"type": "refusal", "name": "check"}
        else:
            answer = {"type": "choice", "name": "check", "choice": "existing_tests", "confidence": 0.5,
                      "probabilities": [{"value": "existing_tests", "probability": 0.7},
                                        {"value": "patch_static", "probability": 0.3}]}
        return httpx.Response(200, json={"model": "gpt-6-luna", "answers": [answer], "usage": {
            "input_tokens": 2000, "input_tokens_details": {"cached_tokens": 1000}, "output_tokens": 3}})

    oai = decide.OpenAIDecisionsProvider(client=mock_client(handler))
    ready = oai.ready("packet")
    assert ready.value == 0.72 and ready.cost == pytest.approx(1000 * 0.10e-6 + 1000 * 0.01e-6)
    assert oai.choose("p", {"existing_tests": "a", "patch_static": "b"}).probabilities == {
        "existing_tests": 0.7, "patch_static": 0.3}
    with pytest.raises(decide.DecisionError):
        oai.choose("p", {"refuse_me": "a", "patch_static": "b"})


def test_provider_retries_then_fails(monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "k")
    monkeypatch.setattr(decide.time, "sleep", lambda s: None)
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(529, text="overloaded")

    with pytest.raises(decide.DecisionError):
        decide.JevProvider(client=mock_client(handler)).ready("p")
    assert len(calls) == 4


class FakeProvider:
    def __init__(self, p_ready=0.2, choice="repro_rerun", fail=False):
        self.p_ready, self.choice_value, self.fail, self.packets = p_ready, choice, fail, []

    def ready(self, packet):
        if self.fail:
            raise decide.DecisionError("down")
        self.packets.append(packet)
        return Answer(self.p_ready, latency=0.1, model="fake")

    def choose(self, packet, options):
        self.packets.append(packet)
        return Answer(self.choice_value, probabilities={k: 1 / len(options) for k in options}, latency=0.1)


def fake_agent():
    return SimpleNamespace(gate_events=[], extra_template_vars={"task": "issue"}, messages=[], n_calls=5,
                           env=SimpleNamespace(container_id="cid"))


def test_reject_once_uses_published_message_then_accepts():
    gate, agent = PolicyGate("R"), fake_agent()
    first = gate(agent, PATCH, 0, [])
    assert not first.accept and first.message == decide.REJECT_MESSAGE
    assert gate(agent, PATCH, 0, []).accept


def test_judge_continues_below_tau_and_caps_judged_submissions():
    provider = FakeProvider(p_ready=0.2)
    gate, agent = PolicyGate("B-jev", {"jev": provider}), fake_agent()
    first = gate(agent, PATCH, 0, [])
    assert not first.accept and first.message == decide.JUDGE_MESSAGE and agent.gate_events[0]["p_ready"] == 0.2
    assert not gate(agent, PATCH, 0, []).accept
    third = gate(agent, PATCH, 0, [])
    assert third.accept and agent.gate_events[2]["capped"]


def test_judge_accepts_at_tau_and_fails_open_on_errors():
    assert PolicyGate("B-oai", {"oai": FakeProvider(p_ready=0.5)})(fake_agent(), PATCH, 0, []).accept
    agent = fake_agent()
    assert PolicyGate("B-oai", {"oai": FakeProvider(fail=True)})(agent, PATCH, 0, []).accept
    assert "down" in agent.gate_events[0]["error"]


class FakeSandbox:
    available = {"existing_tests": "python -m pytest -q t.py", "repro_rerun": "python reproduce.py",
                 "patch_static": "patch_static"}

    def __init__(self, image, env, submission):
        self.prep = {"applied": True}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def options(self, facts):
        return dict(self.available)

    def run(self, name, command):
        return SimpleNamespace(as_dict=lambda: {"name": name, "command": command, "exit_code": 1, "seconds": 3.0,
                                                "output": f"output of {name}"})


@pytest.fixture
def fake_checks(monkeypatch):
    monkeypatch.setattr(decide, "committed", lambda cid: contextlib.nullcontext("img"))
    monkeypatch.setattr(decide, "CheckSandbox", FakeSandbox)
    monkeypatch.setattr(decide, "container_manifest", lambda cid, paths: {"diff": "same"})
    monkeypatch.setattr(decide, "trajectory_facts", lambda messages: FACTS)


def test_c_uses_rule_and_d_uses_provider_choice(fake_checks):
    agent = fake_agent()
    c = PolicyGate("C-jev", {"jev": FakeProvider(p_ready=0.1)})(agent, PATCH, 0, [])
    event = agent.gate_events[0]
    assert event["check"] == "existing_tests" and event["selected_by"] == "rule" and event["agent_unchanged"]
    assert "output of existing_tests" in c.message
    agent = fake_agent()
    provider = FakeProvider(p_ready=0.9, choice="repro_rerun")
    d = PolicyGate("D-jev", {"jev": provider})(agent, PATCH, 0, [])
    event = agent.gate_events[0]
    assert d.accept and event["check"] == "repro_rerun" and event["selected_by"] == "model"
    assert event["rule_would_pick"] == "existing_tests" and len(event["calls"]) == 2
    assert "None was run." in provider.packets[0] and "output of repro_rerun" in provider.packets[1]


def test_single_option_needs_no_choice_call(fake_checks, monkeypatch):
    monkeypatch.setattr(FakeSandbox, "available", {"patch_static": "patch_static"})
    agent = fake_agent()
    PolicyGate("D-oai", {"oai": FakeProvider(p_ready=0.9)})(agent, PATCH, 0, [])
    assert agent.gate_events[0]["selected_by"] == "only option" and len(agent.gate_events[0]["calls"]) == 1
