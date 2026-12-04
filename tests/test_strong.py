"""v3: a stronger reviewer (fixed critic protocol, gpt-5.4) guiding the original coder, and gpt-5.4 as the coder."""

import json
from types import SimpleNamespace

import pytest

from gate import review, run, run2
from gate.common import CODING_MODEL, PRICES, ROOT, STRONG_MODEL, coding_cost
from gate.decide import REJECT_MESSAGE

VERDICT = {"done": False, "feedback": "empty input crashes",
           "checklist": [{"requirement": "handles empty input", "met": False, "evidence": "ran f([]) -> IndexError"}]}


def agent():
    return SimpleNamespace(gate_events=[])


def test_strong_review_configs_use_the_k_and_rk_protocols_unchanged():
    ev = {"objection": True, "critic_verdict": VERDICT}
    for strong, base in run2.STRONG_REVIEW.items():
        a, b = agent(), agent()
        got, want = run2.make_gate(strong, ev, None)(a, "p", 0, []), run2.make_gate(base, ev, None)(b, "p", 0, [])
        assert (got.accept, got.message) == (want.accept, want.message)
        assert a.gate_events[0]["config"] == strong
    assert run2.make_gate("KS", {"objection": False}, None)(agent(), "p", 0, []).accept
    no_obj = run2.make_gate("RKS", {"objection": False}, None)(agent(), "p", 0, [])
    assert not no_obj.accept and no_obj.message == REJECT_MESSAGE


def test_strong_review_is_charged_the_critic_like_k():
    ev = {"critic_cost": 0.2, "critic_seconds": 50.0}
    assert run2.charged("KS", ev) == run2.charged("K", ev) == (0.2, 50.0)
    assert run2.charged("RKS", ev) == run2.charged("RK", ev)


def test_critic_cap_scales_with_price_so_the_token_budget_is_fixed():
    assert review.critic_cost_limit(CODING_MODEL) == pytest.approx(review.CRITIC_COST)
    ratio = PRICES[STRONG_MODEL]["input"] / PRICES[CODING_MODEL]["input"]
    assert review.critic_cost_limit(STRONG_MODEL) == pytest.approx(review.CRITIC_COST * ratio)


def test_strong_model_prices_match_the_pricing_page_and_the_registry():
    assert PRICES[STRONG_MODEL] == {"input": 2.5e-6, "cached": 0.25e-6, "output": 15e-6}
    registry = json.loads((ROOT / "configs/model_registry.json").read_text())
    for name in (STRONG_MODEL, f"openai/{STRONG_MODEL}"):
        assert registry[name]["input_cost_per_token"] == PRICES[STRONG_MODEL]["input"]
        assert registry[name]["output_cost_per_token"] == PRICES[STRONG_MODEL]["output"]
    usage = {"prompt": 1000, "cached": 400, "completion": 100}
    assert coding_cost(usage, STRONG_MODEL) == pytest.approx(600 * 2.5e-6 + 400 * 0.25e-6 + 100 * 15e-6)


def test_only_the_model_changes_between_coder_configs():
    agent_m, model_m, env_m = run.mini_config()
    agent_s, model_s, env_s = run.mini_config(STRONG_MODEL)
    assert model_m["model_name"] == f"openai/{CODING_MODEL}" and model_s["model_name"] == f"openai/{STRONG_MODEL}"
    assert agent_m == agent_s and env_m == env_s
    assert {k: v for k, v in model_m.items() if k != "model_name"} == {k: v for k, v in model_s.items() if k != "model_name"}


def test_snapshot_tags_do_not_collide_across_coder_models():
    unit = "astropy__astropy-13398__r1"
    assert run.snapshot_tag(unit) == "gate-snap:astropy-astropy-13398-r1"
    assert run.snapshot_tag(unit, STRONG_MODEL) != run.snapshot_tag(unit)


def test_imported_prefix_points_at_the_source_state_and_copies_its_patch(tmp_path):
    source = tmp_path / "dev2"
    (source / "patches").mkdir(parents=True)
    (source / "states").mkdir()
    (source / "states" / "u.json").write_text("{}")
    (source / "patches" / "abc.diff").write_text("diff --git a/x b/x\n")
    saved = {}
    phase = SimpleNamespace(dir=tmp_path / "dev2-sr", save_patch=lambda text: saved.setdefault("patch", text))
    prefix = {"unit": "u", "submitted": True, "state": "states/u.json", "submission_sha": "abc", "api_cost": 0.1}
    got = run2.imported(phase, source, prefix)
    assert (phase.dir / got["state"]).resolve() == (source / "states" / "u.json").resolve()
    assert saved["patch"] == "diff --git a/x b/x\n" and got["source_phase"] == "dev2" and prefix["state"] == "states/u.json"


def test_strong_review_configs_cannot_mix_with_the_original_critic():
    run2.check_configs(["KS", "RKS"], STRONG_MODEL)
    run2.check_configs(["K", "RK", "R"], None)
    for configs, critic in ((["KS"], None), (["K", "KS"], STRONG_MODEL), (["K"], STRONG_MODEL)):
        with pytest.raises(ValueError):
            run2.check_configs(configs, critic)


def test_critic_final_verdict_turn_counts_toward_its_tokens(tmp_path):
    """The verdict turn ends with no tool call (the FormatError path); its tokens must reach the ledger's cost."""
    from minisweagent.environments.local import LocalEnvironment
    from minisweagent.exceptions import FormatError

    from gate.common import coding_usage
    from tests.fakes import ScriptedModel

    class Model(ScriptedModel):
        def query(self, messages, **kwargs):
            if sum(1 for m in messages if m.get("role") == "assistant") == 0:
                return super().query(messages)
            raise FormatError({"role": "user", "content": "no tool calls", "extra": {
                "interrupt_type": "FormatError", "cost": 0.02,
                "response": {"choices": [{"message": {"content": json.dumps(VERDICT)}}],
                             "usage": {"prompt_tokens": 500, "completion_tokens": 50}}}})

    critic = review.CriticAgent(Model([["echo probing"]]), LocalEnvironment(cwd=str(tmp_path)),
                                system_template=review.CRITIC_SYSTEM, instance_template=review.CRITIC_USER,
                                step_limit=10, cost_limit=1.0)
    assert critic.run(task="t", changes="d")["exit_status"] == "Verdict"
    usage = coding_usage(critic.messages)
    assert usage["calls"] == 2 and usage["prompt"] == 100 + 500 and usage["completion"] == 10 + 50


def test_global_spend_takes_the_larger_critic_cost_for_older_evidence(tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    rows = [{"kind": "prefix", "api_cost": 1.0},
            {"kind": "evidence", "api_cost": 0.04, "critic_cost": 0.04, "critic_mini_cost": 0.05},
            {"kind": "evidence", "api_cost": 0.06, "critic_cost": 0.06, "critic_mini_cost": 0.06}]
    (d / "ledger.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    assert run2.total_spend(tmp_path) == pytest.approx(1.0 + 0.05 + 0.06)


def test_v2_policy_cost_charges_the_full_review_only_where_the_critic_is_charged():
    from gate.analyze2 import run_rows
    records = [{"kind": "prefix", "unit": "u", "task": "t", "submission_sha": "s", "api_cost": 0.1},
               {"kind": "evidence", "unit": "u", "critic_cost": 0.04, "critic_mini_cost": 0.05},
               {"kind": "branch", "unit": "u", "task": "t", "repeat": 1, "config": "K", "api_cost": 0.02,
                "charged_cost": 0.04, "final_sha": "s"},
               {"kind": "branch", "unit": "u", "task": "t", "repeat": 1, "config": "R", "api_cost": 0.08,
                "charged_cost": 0.0, "final_sha": "s"}]
    cost = {r["config"]: r["policy_cost"] for r in run_rows(records, {}, {})}
    assert cost["K"] == pytest.approx(0.1 + 0.02 + 0.05) and cost["R"] == pytest.approx(0.1 + 0.08)
