import json
import random

import pytest

from gate import tasks


def fake_rows(n=400, seed=0):
    rng = random.Random(seed)
    repos = ["django/django", "sympy/sympy", "sphinx-doc/sphinx", "astropy/astropy", "pytest-dev/pytest", "psf/requests"]
    rows = []
    for i in range(n):
        rows.append({
            "instance_id": f"x__y-{i}",
            "repo": rng.choice(repos),
            "base_commit": "abc",
            "problem_statement": "issue",
            "difficulty": rng.choice(list(tasks.STRATA) + [">4 hours"]),
            "patch": "GOLD", "test_patch": "TESTS", "FAIL_TO_PASS": "[]",
        })
    return rows


def test_selection_is_deterministic_and_meets_quotas():
    rows = fake_rows()
    a, b = tasks.select(rows), tasks.select(list(reversed(rows)))
    assert [t["instance_id"] for t in a["heldout"]] == [t["instance_id"] for t in b["heldout"]]
    assert len(a["dev"]) == sum(tasks.DEV_QUOTA)
    assert len(a["heldout"]) == sum(tasks.HELDOUT_QUOTA)
    assert len(a["reserve"]) == sum(tasks.RESERVE_QUOTA)
    assert sum(t["pilot"] for t in a["heldout"]) == sum(tasks.PILOT_QUOTA)


def test_dev_and_heldout_are_repository_disjoint_and_capped():
    out = tasks.select(fake_rows())
    assert all(t["repo"] in tasks.DEV_REPOS for t in out["dev"])
    assert not any(t["repo"] in tasks.DEV_REPOS for t in out["heldout"] + out["reserve"])
    for name in ("heldout", "reserve"):
        counts = {}
        for t in out[name]:
            counts[t["repo"]] = counts.get(t["repo"], 0) + 1
        assert max(counts.values()) <= tasks.REPO_CAP
    ids = [t["instance_id"] for t in out["heldout"] + out["reserve"]]
    assert len(ids) == len(set(ids))


def test_task_files_never_carry_evaluator_fields(tmp_path):
    out = tasks.select(fake_rows())
    for t in out["heldout"]:
        assert not {"patch", "test_patch", "FAIL_TO_PASS", "PASS_TO_PASS", "hints_text"} & set(t)
    (tmp_path / "heldout.json").write_text(json.dumps(out["heldout"]))
    assert tasks.load_tasks("heldout", tmp_path)
    leaky = [dict(out["heldout"][0], test_patch="x")]
    (tmp_path / "bad.json").write_text(json.dumps(leaky))
    with pytest.raises(ValueError):
        tasks.load_tasks("bad", tmp_path)


def test_image_name_matches_mini_rule():
    assert tasks.image_name("django__django-11099") == "docker.io/swebench/sweb.eval.x86_64.django_1776_django-11099:latest"
