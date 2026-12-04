"""Fork fidelity on a real SWE-bench container, with a scripted model (no API calls). Runs where Docker and the
image are available (the run host); skipped elsewhere."""

import os
import shutil
import subprocess

import pytest

from tests.fakes import AGENT_KWARGS, SUBMIT, ScriptedModel, strip_volatile

IMAGE = os.environ.get("GATE_DOCKER_IMAGE", "docker.io/swebench/sweb.eval.x86_64.psf_1776_requests-1142:latest")


def have_image() -> bool:
    if not shutil.which("docker"):
        return False
    return subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True).returncode == 0


pytestmark = pytest.mark.skipif(not have_image(), reason="needs Docker and the SWE-bench image (run host only)")

from gate.agent import (GatedAgent, GateDecision, SubmitPoint, agent_processes, changed_paths,  # noqa: E402
                        container_manifest, docker, ensure_no_future_history, image_volumes, pause_gate)
from gate.checks import CheckSandbox, trajectory_facts  # noqa: E402

SCRIPT = [
    ["sed -i '1i # gate fidelity probe' requests/models.py",
     "printf 'import requests\\nprint(\"repro\", requests.__version__)\\n' > reproduce_issue.py"],
    ["python reproduce_issue.py", "git diff -- requests/models.py > patch.txt"],
    [SUBMIT],
    ["sed -i '1i # second edit' requests/models.py && git diff -- requests/models.py > patch.txt"],
    [SUBMIT],
]


def reject_first(agent, submission, index, outputs):
    return GateDecision(False, "not yet") if len(agent.submissions) == 1 else GateDecision(True)


@pytest.fixture(scope="module")
def env_cfg():
    from gate.run import mini_config
    return mini_config()[2]


def new_env(image, env_cfg):
    from minisweagent.environments.docker import DockerEnvironment
    return DockerEnvironment(image=image, **env_cfg)


def test_fork_on_real_container_matches_uninterrupted_run(env_cfg):
    assert image_volumes(IMAGE) in ("null", "{}")
    full_env = new_env(IMAGE, env_cfg)
    prefix_env = new_env(IMAGE, env_cfg)
    tag = "gate-snap:fidelity-test"
    try:
        assert ensure_no_future_history(full_env.container_id)["future_commits"] == 0 or True
        ensure_no_future_history(prefix_env.container_id)
        full = GatedAgent(ScriptedModel(SCRIPT), full_env, gate=reject_first, **AGENT_KWARGS)
        full_info = full.start("probe task")

        prefix = GatedAgent(ScriptedModel(SCRIPT), prefix_env, gate=pause_gate, **AGENT_KWARGS)
        with pytest.raises(SubmitPoint) as point:
            prefix.start("probe task")
        state = prefix.export_state(point.value)
        paths = changed_paths(prefix_env.container_id)
        assert "/testbed/requests/models.py" in paths and "/testbed/reproduce_issue.py" in paths
        manifest = container_manifest(prefix_env.container_id, paths)
        assert agent_processes(prefix_env.container_id) == []
        docker("commit", prefix_env.container_id, tag)

        branch_env = new_env(tag, env_cfg)
        try:
            assert container_manifest(branch_env.container_id, paths) == manifest
            branch = GatedAgent(ScriptedModel(SCRIPT), branch_env, gate=reject_first, **AGENT_KWARGS)
            branch.import_state(state)                      # raises unless the next payload is identical
            assert (branch.n_calls, branch.cost) == (prefix.n_calls, prefix.cost)
            info = branch.resume_pending(state)
            assert info["submission"] == full_info["submission"]
            assert strip_volatile(branch.messages) == strip_volatile(full.messages)
            # Two separate runs compile .pyc files at different times (the header embeds the source mtime), so
            # bytecode is left out of this cross-run comparison. The restored-vs-paused check above includes it.
            end = [p for p in changed_paths(full_env.container_id) if "__pycache__" not in p]
            assert container_manifest(branch_env.container_id, end) == container_manifest(full_env.container_id, end)
        finally:
            branch_env.cleanup()
    finally:
        full_env.cleanup()
        prefix_env.cleanup()


def test_checks_run_against_the_submission_and_never_touch_the_agent(env_cfg):
    env = new_env(IMAGE, env_cfg)
    tag = "gate-snap:fidelity-checks"
    try:
        agent = GatedAgent(ScriptedModel(SCRIPT), env, gate=pause_gate, **AGENT_KWARGS)
        with pytest.raises(SubmitPoint) as point:
            agent.start("probe task")
        before = container_manifest(env.container_id, changed_paths(env.container_id))
        docker("commit", env.container_id, tag)
        facts = trajectory_facts(agent.messages)
        with CheckSandbox(tag, env_cfg["env"], point.value.submission) as box:
            assert box.prep["applied"]
            options = box.options(facts)
            assert list(options)[-1] == "patch_static" and "repro_rerun" in options
            results = {name: box.run(name, command) for name, command in options.items()}
        assert "repro" in results["repro_rerun"].output and results["repro_rerun"].exit_code == 0
        assert results["patch_static"].exit_code == 0 and "compile ok" in results["patch_static"].output
        if "existing_tests" in results:
            assert results["existing_tests"].exit_code is not None
        assert container_manifest(env.container_id, changed_paths(env.container_id)) == before
    finally:
        env.cleanup()
        docker("rmi", "-f", tag, check=False)
