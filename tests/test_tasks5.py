"""v5 task sets: the fresh5b extension is drawn like fresh5, disjoint from it and from every earlier selection."""

from collections import Counter

from gate import tasks5
from gate.tasks import STRATA


def rows(n_per_repo=30):
    out = []
    for repo in ("django/django", "sympy/sympy", "a/a", "b/b", "c/c"):
        for i in range(n_per_repo):
            out.append({"instance_id": f"{repo.split('/')[0]}__{i}", "repo": repo, "base_commit": "x",
                        "problem_statement": "p", "difficulty": STRATA[i % 3]})
    return out


def test_fresh5b_is_disjoint_from_fresh5_and_earlier_sets():
    data = rows()
    used = {"django__0", "sympy__1"}
    first = tasks5.fresh5(data, used)
    second = tasks5.fresh5b(data, used | {t["instance_id"] for t in first})
    ids_first, ids_second = {t["instance_id"] for t in first}, {t["instance_id"] for t in second}
    assert len(second) == sum(tasks5.FRESH5_QUOTA)
    assert not ids_second & (ids_first | used)
    assert all(t["set"] == "fresh5b" for t in second)


def test_fresh5b_keeps_the_quota_and_repository_cap_and_is_deterministic():
    data = rows()
    second = tasks5.fresh5b(data, set())
    by_difficulty = Counter(t["difficulty"] for t in second)
    assert tuple(by_difficulty[s] for s in STRATA) == tasks5.FRESH5_QUOTA
    assert max(Counter(t["repo"] for t in second).values()) <= tasks5.FRESH5_REPO_CAP
    assert second == tasks5.fresh5b(data, set())


def test_fresh5_is_unchanged_by_the_refactor():
    data = rows()
    assert tasks5.fresh5(data, set())[0]["set"] == "fresh5"
