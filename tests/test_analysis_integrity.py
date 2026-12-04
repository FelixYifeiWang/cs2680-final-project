import importlib.util
import json
import re
from pathlib import Path

import numpy as np
import pytest

from gate import analyze, common, evaluate

ROOT = Path(__file__).resolve().parents[1]


# -- statistics ---------------------------------------------------------------------------------------------------
def test_sign_flip_exact_values():
    assert analyze.sign_flip_p([0, 0, 0]) == 1.0
    assert analyze.sign_flip_p([1, 1, 1, 1, 1]) == pytest.approx(2 / 32)      # only all-plus and all-minus as extreme
    assert analyze.sign_flip_p([1, -1]) == 1.0


def test_bootstrap_and_holm():
    lo, hi = analyze.bootstrap_ci([0.0] * 10 + [1.0] * 10)
    assert lo < 0.5 < hi
    assert analyze.holm([0.01, 0.04]) == pytest.approx([0.02, 0.04])
    assert analyze.holm([0.04, 0.01]) == pytest.approx([0.04, 0.02])


def test_auroc_handles_ties_and_one_class():
    assert analyze.auroc([0.9, 0.8, 0.1], [True, True, False]) == 1.0
    assert analyze.auroc([0.5, 0.5], [True, False]) == 0.5
    assert np.isnan(analyze.auroc([0.5], [True]))


def test_repeats_are_averaged_within_tasks_before_contrasts():
    rows = [
        {"config": "D-jev", "task": "t1", "resolved": True, "error": False},
        {"config": "D-jev", "task": "t1", "resolved": False, "error": False},
        {"config": "C-jev", "task": "t1", "resolved": False, "error": False},
        {"config": "C-jev", "task": "t1", "resolved": False, "error": False},
        {"config": "D-jev", "task": "t2", "resolved": True, "error": False},
        {"config": "C-jev", "task": "t2", "resolved": True, "error": False},
    ]
    result = analyze.contrast(analyze.task_means(rows, "resolved"), "D-jev", "C-jev")
    assert result["tasks"] == 2 and result["diffs"] == {"t1": 0.5, "t2": 0.0}
    assert result["mean_diff"] == pytest.approx(0.25)


def test_report_end_to_end_on_a_synthetic_phase(tmp_path, monkeypatch):
    monkeypatch.setattr(analyze, "RESULTS", tmp_path)
    ledger = common.Ledger(tmp_path / "raw" / "syn" / "ledger.jsonl")
    verdicts = common.Ledger(tmp_path / "eval" / "syn" / "verdicts.jsonl")
    for t in range(6):
        task = f"task{t}"
        unit = f"{task}__r1"
        ledger.write({"kind": "prefix", "unit": unit, "task": task, "repeat": 1, "submission_sha": f"{task}-a",
                      "api_cost": 0.1, "t_model": 10, "t_cmd": 5, "submitted": True})
        verdicts.write({"instance_id": task, "patch_sha": f"{task}-a", "resolved": False, "status": "graded"})
        verdicts.write({"instance_id": task, "patch_sha": f"{task}-d", "resolved": True, "status": "graded"})
        for config in analyze.CONFIGS:
            fixed = config.startswith("D")
            ledger.write({"kind": "branch", "unit": unit, "task": task, "repeat": 1, "config": config,
                          "final_sha": f"{task}-d" if fixed else f"{task}-a", "api_cost": 0.05 if fixed else 0.0,
                          "t_model": 3, "t_cmd": 1, "t_gate": 2, "exit_status": "Submitted",
                          "gate_events": [{"accept": not fixed, "tests_after_last_edit": False}]})
    text = analyze.report(["syn"], tmp_path / "out")
    primary = json.loads((tmp_path / "out" / "primary.json").read_text())
    assert primary[0]["mean_diff"] == 1.0 and primary[0]["tasks"] == 6
    assert primary[0]["p_signflip"] == pytest.approx(2 / 64)
    assert "| D-jev | 6 | 1.000" in text and "Helpful" in text


# -- grading bookkeeping ------------------------------------------------------------------------------------------
def test_evaluation_covers_finals_and_checkpoints_and_slots_distinct_patches():
    records = [
        {"kind": "prefix", "task": "t1", "submission_sha": "p"},
        {"kind": "branch", "task": "t1", "final_sha": "f", "submissions": ["p", "f"],
         "gate_events": [{"submission_sha": "p"}, {"submission_sha": "f"}]},
        {"kind": "branch", "task": "t2", "final_sha": "g", "gate_events": []},
    ]
    assert evaluate.needed(records) == {("t1", "p"), ("t1", "f"), ("t2", "g")}
    groups = evaluate.slots(sorted(evaluate.needed(records)))
    assert [sorted(g) for g in groups] == [[("t1", "f"), ("t2", "g")], [("t1", "p")]]


# -- integrity ----------------------------------------------------------------------------------------------------
EVALUATOR_ONLY = re.compile(r"swebench\.harness|FAIL_TO_PASS|PASS_TO_PASS|test_patch|get_test_directives"
                            r"|MAP_REPO_VERSION_TO_SPECS|eval\.sh|hints_text")


@pytest.mark.parametrize("module", ["agent", "checks", "decide", "run", "common", "review", "run2"])
def test_run_path_never_touches_evaluator_only_information(module):
    source = (ROOT / "gate" / f"{module}.py").read_text()
    assert not EVALUATOR_ONLY.search(source), f"gate/{module}.py mentions evaluator-only information"


def test_files_with_keys_finds_planted_values(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-" + "x" * 30)
    monkeypatch.setenv("TYPESAFE_API_KEY", "apikey_" + "y" * 30)
    (tmp_path / "clean.json").write_text("{}")
    (tmp_path / "leak.json").write_text(json.dumps({"h": "Bearer apikey_" + "y" * 30}))
    assert common.files_with_keys([tmp_path]) == [tmp_path / "leak.json"]


def test_session_packager_scans_and_scrubs_project_keys(tmp_path, monkeypatch):
    if not (ROOT.parent / "package_agent_sessions.py").exists():
        pytest.skip("the session packager lives in the course repository root, not on the run host")
    monkeypatch.setattr("sys.dont_write_bytecode", True)     # no __pycache__ in the repository root
    spec = importlib.util.spec_from_file_location("pk", ROOT.parent / "package_agent_sessions.py")
    pk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pk)
    fake = "apikey_" + "Q" * 40
    keyfile = tmp_path / "env"
    keyfile.write_text(f"TYPESAFE_API_KEY={fake}\nOTHER=1\n")
    monkeypatch.setattr(pk, "PROJECT_KEY_FILE", keyfile)
    for name in pk.PROJECT_KEY_NAMES:
        monkeypatch.delenv(name, raising=False)
    assert pk.SECRET_RE.search(f"x {fake} y")
    import io
    src, dst = io.BytesIO(f"token: {fake}".encode()), io.BytesIO()
    assert pk.redact_stream(src, dst, pk.key_pattern(pk.server_keys()), 256) == 1
    assert fake.encode() not in dst.getvalue()
