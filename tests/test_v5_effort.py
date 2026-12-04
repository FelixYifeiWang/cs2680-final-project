"""v5 analysis: the pre-registered fresh-task criteria (DURING5.md) are computed by code, not read off tables."""

import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("v5_effort", Path(__file__).resolve().parents[1] / "analysis" / "v5_effort.py")
assert SPEC and SPEC.loader
v5 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(v5)


def comp(a, b, diff=0.0, lo=-0.01, hi=0.01, p=1.0, cost=(1.0, 0.9, 1.1), wall=(1.0, 0.9, 1.1)):
    return {"a": a, "b": b, "tasks": 40, "diff": diff, "lo": lo, "hi": hi, "p": p, "wins": 0, "losses": 0,
            "cost_ratio": cost, "wall_ratio": wall}


def test_benefit_a_needs_no_worse_than_h_and_both_ratios_below_one():
    ok = comp("RS", "H", lo=-0.04, cost=(0.6, 0.5, 0.7), wall=(0.5, 0.4, 0.6))
    assert v5.benefit_a(ok)
    assert not v5.benefit_a({**ok, "lo": -0.06})                     # quality not established within delta
    assert not v5.benefit_a({**ok, "wall_ratio": (0.9, 0.8, 1.02)})  # runtime saving not established


def test_benefit_b_needs_a_gain_over_l_and_a_cost_below_h():
    vs_l = comp("RS", "L", diff=0.1, lo=0.02, hi=0.2)
    vs_h = comp("RS", "H", cost=(0.7, 0.6, 0.8))
    assert v5.benefit_b(vs_l, vs_h)
    assert not v5.benefit_b({**vs_l, "lo": 0.0}, vs_h)               # interval must be above 0
    assert not v5.benefit_b(vs_l, {**vs_h, "cost_ratio": (0.9, 0.8, 1.01)})


def test_decision_bar_needs_a_clear_win_and_no_loss():
    cheaper = comp("OS", "RS", diff=-0.02, lo=-0.1, hi=0.06, cost=(0.85, 0.75, 0.95), wall=(0.95, 0.85, 1.05))
    assert v5.decision_bar(cheaper)
    assert not v5.decision_bar({**cheaper, "diff": -0.06})            # loses more than delta in solve rate
    assert not v5.decision_bar({**cheaper, "wall_ratio": (1.12, 1.0, 1.25)})  # loses more than 10% in runtime
    assert not v5.decision_bar(comp("JS", "RS"))                       # no clear win on anything


def test_criteria_table_reports_each_arm_with_holm_adjusted_p():
    results = [comp("RS", "H", lo=-0.04, p=0.5, cost=(0.6, 0.5, 0.7), wall=(0.5, 0.4, 0.6)),
               comp("RS", "L", diff=0.1, lo=0.02, p=0.01),
               comp("JS", "H", p=1.0), comp("JS", "L", p=0.2), comp("OS", "H", p=1.0), comp("OS", "L", p=0.3),
               comp("JS", "RS", p=1.0), comp("OS", "RS", p=0.04)]
    lines = v5.criteria_table(results)
    text = "\n".join(lines)
    assert "| RS | yes | yes |" in text                                 # both criteria pass
    assert "| JS | no | no |" in text                                   # neither: ratios vs H not below 1, no gain over L
    assert "Holm" in text
    assert "| JS vs RS |" in text and "| OS vs RS |" in text


def test_verdicts_count_a_patch_that_errors_twice_as_unsolved():
    lines = [{"instance_id": "t", "patch_sha": "a", "status": "error", "resolved": None},
             {"instance_id": "t", "patch_sha": "a", "status": "error", "resolved": None},
             {"instance_id": "t", "patch_sha": "b", "status": "error", "resolved": None},
             {"instance_id": "t", "patch_sha": "c", "status": "error", "resolved": None},
             {"instance_id": "t", "patch_sha": "c", "status": "graded", "resolved": True}]
    verdicts = v5.verdict_map(lines)
    assert verdicts[("t", "a")] is False            # two harness errors: unsolved, as SWE-bench counts errors
    assert ("t", "b") not in verdicts               # one error: still pending a regrade
    assert verdicts[("t", "c")] is True             # a later grade wins
