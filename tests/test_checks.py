import pytest

from gate import checks


def conv(*commands):
    """Messages for a run that issued these (command, returncode, output) triples, one per step."""
    messages = []
    for i, (command, code, output) in enumerate(commands):
        messages.append({"role": "assistant", "extra": {"actions": [{"command": command, "tool_call_id": f"c{i}"}]}})
        messages.append({"role": "tool", "tool_call_id": f"c{i}", "extra": {"returncode": code, "raw_output": output}})
    return messages


@pytest.mark.parametrize("command,edit", [
    ("sed -i 's/a/b/' src/pkg/mod.py", True),
    ("cat > src/pkg/mod.py <<'EOF'\nx\nEOF", True),
    ("python - <<'EOF'\nopen('a.py','w').write('x')\nEOF", True),
    ("cat > reproduce_issue.py <<'EOF'\nprint(1)\nEOF", False),
    ("git diff -- src/pkg/mod.py > patch.txt", False),
    ("grep -rn foo src 2>&1 | head", False),
    ("python reproduce_issue.py > /dev/null", False),
    ("cd /testbed && python - <<'PY'\nimport requests\nprint(requests.Request('GET', 'x').prepare().headers)\nPY", False),
    ("python - <<'PY'\nfrom pathlib import Path\np = Path('requests/models.py')\np.write_text(p.read_text().replace('a', 'b'))\nPY", True),
    ("python -c \"import pkg; print(pkg.f())\"", False),
    ("python -c \"open('pkg/mod.py', 'w').write('x')\"", True),
])
def test_source_edit_heuristic(command, edit):
    assert checks.is_source_edit(command) is edit


def test_inline_repro_after_an_inline_edit_counts_as_evidence_after_the_edit():
    facts = checks.trajectory_facts(conv(
        ("python - <<'PY'\nfrom pathlib import Path\nPath('pkg/mod.py').write_text('fixed')\nPY", 0, ""),
        ("python - <<'PY'\nimport pkg\nprint(pkg.f())\nPY", 0, "ok"),
    ))
    assert facts["last_edit"] == 0 and facts["repro_after_last_edit"]


def test_edit_and_run_in_one_command_counts_as_after_the_edit():
    facts = checks.trajectory_facts(conv(("sed -i 's/a/b/' pkg/mod.py && python -m pytest -q tests/test_mod.py", 0, "1 passed")))
    assert facts["tests_after_last_edit"]


def test_facts_track_evidence_after_last_edit():
    facts = checks.trajectory_facts(conv(
        ("cat > reproduce.py <<'EOF'\nimport pkg\nEOF", 0, ""),
        ("python reproduce.py", 1, "Traceback"),
        ("sed -i 's/a/b/' pkg/mod.py", 0, ""),
        ("python reproduce.py", 0, "ok"),
    ))
    assert facts["repro_after_last_edit"] and not facts["tests_after_last_edit"]
    assert facts["repro_command"] == "python reproduce.py"
    assert facts["latest_evidence"]["output"] == "ok"


def test_test_runs_before_the_edit_do_not_count():
    facts = checks.trajectory_facts(conv(
        ("python -m pytest tests/test_mod.py -q", 0, "3 passed"),
        ("sed -i 's/a/b/' pkg/mod.py", 0, ""),
    ))
    assert not facts["tests_after_last_edit"] and facts["repro_command"] is None


@pytest.mark.parametrize("tests_after,repro_after,available,expected", [
    (False, False, ["existing_tests", "repro_rerun", "patch_static"], "existing_tests"),
    (True, False, ["existing_tests", "repro_rerun", "patch_static"], "repro_rerun"),
    (True, True, ["existing_tests", "repro_rerun", "patch_static"], "existing_tests"),
    (False, False, ["repro_rerun", "patch_static"], "repro_rerun"),
    (False, True, ["repro_rerun", "patch_static"], "patch_static"),
    (True, True, ["patch_static"], "patch_static"),
])
def test_rule_choice(tests_after, repro_after, available, expected):
    facts = {"tests_after_last_edit": tests_after, "repro_after_last_edit": repro_after}
    assert checks.rule_choice(facts, available) == expected


def test_patch_file_parsing():
    patch = ("diff --git a/pkg/mod.py b/pkg/mod.py\n--- a/pkg/mod.py\n+++ b/pkg/mod.py\n@@ -1 +1 @@\n-a\n+b\n"
             "diff --git a/pkg/new.py b/pkg/new.py\nnew file mode 100644\n--- /dev/null\n+++ b/pkg/new.py\n@@ -0,0 +1 @@\n+x\n")
    assert checks.changed_files(patch) == ["pkg/mod.py", "pkg/new.py"]
    assert checks.created_files(patch) == ["pkg/new.py"]
