"""The guard command is really run before a run's command: with a stand-in guard (`samples.FAKE_GUARD`, not the guard of this
machine) each kind of answer is given and the command is run or not, and the worktree is taken away when it is not; and what the
guard is given on its standard input and in its environment is the same with a folder asked for and without."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.remote_run import guard_check, guard_judgement, run_state, runner, worktree
from backend.remote_run.request_judgement import RunRequest
from backend.tests.async_run import run
from backend.tests.remote_run.samples import GIT_TEST_TIMEOUT_SEC, REPO_NAME, Platform, fake_guard, git
from backend.tests.remote_run.samples import _seed, platform  # noqa: F401  (= fixtures, shared)

pytestmark = pytest.mark.timeout(GIT_TEST_TIMEOUT_SEC)

#: A guard that does not answer is waited for this long in the tests (the real wait is `guard_check.GUARD_TIMEOUT_SEC`)
SHORT_TIMEOUT_SEC = 0.5


@pytest.fixture(autouse=True)
def _no_run_held(monkeypatch):
    runner._held.clear()
    runner._tasks.clear()
    monkeypatch.setattr(guard_check, "GUARD_TIMEOUT_SEC", SHORT_TIMEOUT_SEC)
    yield
    runner._held.clear()
    runner._tasks.clear()


def _request(stage: Platform, marker: Path, cwd: str | None = None) -> RunRequest:
    return RunRequest(REPO_NAME, stage.head, "unit:one", ("sh", "-c", f"echo ran > {marker}"), cwd)


def _worktrees(stage: Platform) -> list[Path]:
    folder = stage.clone.with_name("proj.worktrees") / worktree.WORKTREES_FOLDER
    return list(folder.iterdir()) if folder.exists() else []


@pytest.mark.parametrize("mode", ["allow-empty", "allow-json"])
def test_a_guard_that_lets_the_command_run_has_it_run_and_the_worktree_is_taken_away_after(platform, tmp_path, mode):
    check, _ = fake_guard(tmp_path, mode)
    marker = tmp_path / "ran.txt"

    async def scenario() -> None:
        run_id = await runner.start(_request(platform, marker), platform.clone, check)
        await runner._tasks[run_id]

    run(scenario())
    assert marker.read_text() == "ran\n" and _worktrees(platform) == []


@pytest.mark.parametrize("mode, code", [
    ("deny", guard_judgement.GUARD_REFUSED), ("exit-2", guard_judgement.GUARD_REFUSED),
    ("updated-input", guard_judgement.GUARD_REFUSED), ("exit-1", guard_judgement.GUARD_FAILED),
    ("wait", guard_judgement.GUARD_FAILED), ("garbage", guard_judgement.GUARD_FAILED)])
def test_a_guard_that_does_not_let_the_command_run_has_nothing_run_and_the_worktree_taken_away(platform, tmp_path, mode, code):
    check, record = fake_guard(tmp_path, mode)
    marker = tmp_path / "ran.txt"
    with pytest.raises(runner.NotStarted) as refused:
        run(runner.start(_request(platform, marker), platform.clone, check))
    assert refused.value.code == code
    assert not marker.exists() and _worktrees(platform) == [] and runner._held == {} and runner._tasks == {}
    assert "unit-one" not in git(platform.clone, "worktree", "list") and not run_state.runs_dir().exists()


def test_the_reason_of_the_guard_is_in_the_refusal(platform, tmp_path):
    for mode, reason in (("deny", "no run here"), ("exit-2", "the reason")):
        check, _ = fake_guard(tmp_path, mode)
        with pytest.raises(runner.NotStarted) as refused:
            run(runner.start(_request(platform, tmp_path / "ran.txt"), platform.clone, check))
        assert reason in str(refused.value)


def test_a_guard_that_cannot_be_started_is_a_failure_of_the_guard(platform, tmp_path):
    with pytest.raises(runner.NotStarted) as refused:
        run(runner.start(_request(platform, tmp_path / "ran.txt"), platform.clone, [str(tmp_path / "no-such-guard")]))
    assert refused.value.code == guard_judgement.GUARD_FAILED and _worktrees(platform) == []


def test_the_guard_reads_the_run_on_standard_input_and_the_worktree_root_in_the_environment(platform, tmp_path):
    check, record = fake_guard(tmp_path, "allow-empty")
    marker = tmp_path / "ran.txt"

    async def scenario() -> str:
        run_id = await runner.start(_request(platform, marker), platform.clone, check)
        await runner._tasks[run_id]
        return run_id

    run_id = run(scenario())
    seen = json.loads(record.read_text())
    given = json.loads(seen["stdin"])
    root = worktree.worktree_path(platform.clone, "unit:one", platform.head).resolve()   # the real path, links followed
    assert given["cwd"] == seen["work_folder"] == str(root)
    assert given == {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                     "tool_input": {"command": f"sh -c 'echo ran > {marker}'", "description": "remote-run unit:one"},
                     "cwd": str(root), "session_id": f"remote-run-{run_id}"}


def test_the_guard_reads_the_folder_asked_for_as_both_the_cwd_and_the_work_folder(platform, tmp_path):
    check, record = fake_guard(tmp_path, "allow-empty")
    sha = platform.push({"frontend/marker.txt": "x"})
    request = RunRequest(REPO_NAME, sha, "unit:one", ("true",), "frontend")

    async def scenario() -> None:
        run_id = await runner.start(request, platform.clone, check)
        await runner._tasks[run_id]

    run(scenario())
    seen = json.loads(record.read_text())
    expected = str((worktree.worktree_path(platform.clone, "unit:one", sha) / "frontend").resolve())
    assert json.loads(seen["stdin"])["cwd"] == seen["work_folder"] == expected


def test_the_command_is_judged_alone_without_nice_or_the_heavy_run_door(platform, tmp_path):
    check, record = fake_guard(tmp_path, "allow-empty")
    sha = platform.push({".tooling/runners/heavy_run.py": "print('door')\n"})

    async def scenario() -> None:
        run_id = await runner.start(RunRequest(REPO_NAME, sha, "unit:one", ("task", "test"), None), platform.clone, check)
        await runner._tasks[run_id]

    run(scenario())
    assert json.loads(json.loads(record.read_text())["stdin"])["tool_input"]["command"] == "task test"


def test_a_folder_the_commit_lacks_is_refused_before_the_guard_is_asked(platform, tmp_path):
    check, record = fake_guard(tmp_path, "allow-empty")
    with pytest.raises(runner.NotStarted):
        run(runner.start(_request(platform, tmp_path / "ran.txt", cwd="nothing"), platform.clone, check))
    assert not record.exists()
