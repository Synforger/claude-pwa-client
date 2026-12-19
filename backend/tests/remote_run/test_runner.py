"""A run from the commit to its end, with real git: fetch, worktree, the command (exit 0 and exit 3), the worktree taken away, the
log and the state kept, and the refusals to begin."""
from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest

from backend.remote_run import request_judgement, run_state, runner, worktree
from backend.remote_run.request_judgement import RunRequest
from backend.tests.async_run import run
from backend.tests.remote_run.samples import GIT_TEST_TIMEOUT_SEC, REPO_NAME, Platform, git
from backend.tests.remote_run.samples import _seed, platform  # noqa: F401  (= fixtures, shared)

#: The time the files of the old runs were last written (1970, far before any run of a test)
OLD_MTIME = 1.0

pytestmark = pytest.mark.timeout(GIT_TEST_TIMEOUT_SEC)


@pytest.fixture(autouse=True)
def _no_run_held():
    runner._held.clear()
    runner._tasks.clear()
    yield
    runner._held.clear()
    runner._tasks.clear()


def _request(sha: str, command: list[str], label: str = "unit:one", cwd: str | None = None) -> RunRequest:
    return RunRequest(REPO_NAME, sha, label, tuple(command), cwd)


async def _finished(stage: Platform, request: RunRequest) -> run_state.RunState:
    run_id = await runner.start(request, stage.clone, stage.check)
    await runner._tasks[run_id]
    state = runner.current(run_id)
    assert state is not None
    return state


def _worktrees(stage: Platform) -> list[Path]:
    folder = stage.clone.with_name("proj.worktrees") / worktree.WORKTREES_FOLDER
    return list(folder.iterdir()) if folder.exists() else []


def test_a_command_that_ends_with_0_leaves_its_output_in_the_log_and_no_worktree(platform):
    sha = platform.push({"hello.txt": "hello from the commit\n"})
    state = run(_finished(platform, _request(sha, ["cat", "hello.txt"])))
    assert (state.state, state.exit_code, state.ref) == (run_state.DONE, 0, sha)
    assert Path(state.log_path).read_text() == "hello from the commit\n"
    assert _worktrees(platform) == []
    assert "unit-one-" + sha[:7] not in git(platform.clone, "worktree", "list")


def test_a_command_that_ends_with_3_gives_3_and_both_its_outputs_are_in_one_log(platform):
    sha = platform.head
    state = run(_finished(platform, _request(sha, ["sh", "-c", "echo out; echo err >&2; exit 3"])))
    assert (state.state, state.exit_code) == (run_state.DONE, 3)
    assert sorted(Path(state.log_path).read_text().split()) == ["err", "out"]
    assert _worktrees(platform) == []


def test_a_command_that_cannot_be_found_is_127_and_says_so_in_the_log(platform):
    sha = platform.head
    state = run(_finished(platform, _request(sha, ["no-such-command-here"])))
    assert state.exit_code == runner.CANNOT_START_EXIT_CODE
    assert "no-such-command-here" in Path(state.log_path).read_text()


def test_the_state_is_kept_in_a_file_that_says_what_ran(platform):
    sha = platform.push({"f": "x"})
    state = run(_finished(platform, _request(sha, ["true"])))
    assert run_state.load(state.run_id) == state
    assert state.command == ["true"] and state.label == "unit:one" and state.repo == REPO_NAME


def test_the_start_of_a_commit_name_is_read_from_the_fetched_branches(platform):
    sha = platform.push({"g": "x"})
    state = run(_finished(platform, _request(sha[:9], ["true"])))
    assert state.ref == sha and state.exit_code == 0


def test_the_deployed_clone_s_checkout_and_branch_are_not_moved(platform):
    before = git(platform.clone, "rev-parse", "HEAD"), git(platform.clone, "branch", "--show-current")
    sha = platform.push({"h": "x"})
    run(_finished(platform, _request(sha, ["true"])))
    assert (git(platform.clone, "rev-parse", "HEAD"), git(platform.clone, "branch", "--show-current")) == before
    assert not (platform.clone / "h").exists()


def test_the_command_goes_behind_the_commits_heavy_run_door_when_it_has_one(platform):
    sha = platform.push({".tooling/runners/heavy_run.py": "import sys\nprint(sys.argv[1:])\n"})
    state = run(_finished(platform, _request(sha, ["task", "test"], label="unit:two")))
    assert Path(state.log_path).read_text().strip() == "['--where', 'local', '--label', 'unit:two', '--', 'task', 'test']"


def test_the_command_runs_in_the_folder_asked_and_the_heavy_run_door_is_still_the_root_s(platform):
    sha = platform.push({"frontend/marker.txt": "x", ".tooling/runners/heavy_run.py": "import os, sys\nprint(os.getcwd(), sys.argv[0])\n"})
    state = run(_finished(platform, _request(sha, ["true"], cwd="frontend")))
    folder, door = Path(state.log_path).read_text().split()
    assert Path(folder).name == "frontend" and Path(folder, "marker.txt").name == "marker.txt"
    assert door.endswith("/.tooling/runners/heavy_run.py") and "frontend" not in door
    assert state.cwd == "frontend" and run_state.load(state.run_id).cwd == "frontend"


def test_without_the_door_the_command_itself_runs_in_the_folder(platform):
    sha = platform.push({"frontend/marker.txt": "x"})
    state = run(_finished(platform, _request(sha, ["ls"], cwd="frontend")))
    assert Path(state.log_path).read_text().split() == ["marker.txt"]


@pytest.mark.parametrize("cwd", ["missing", "README.md", "frontend/missing"])
def test_a_folder_the_commit_does_not_have_is_refused_and_its_worktree_is_taken_away(platform, cwd):
    sha = platform.push({"frontend/marker.txt": "x"})
    with pytest.raises(runner.NotStarted) as refused:
        run(runner.start(_request(sha, ["true"], cwd=cwd), platform.clone, platform.check))
    assert refused.value.code == request_judgement.BAD_CWD
    assert _worktrees(platform) == [] and runner._held == {} and "unit-one" not in git(platform.clone, "worktree", "list")


def test_a_link_in_the_commit_that_leads_out_of_the_worktree_is_not_a_folder_of_it(platform, tmp_path):
    (platform.pusher / "out").symlink_to(tmp_path)
    sha = platform.push({"x": "x"})
    with pytest.raises(runner.NotStarted) as refused:
        run(runner.start(_request(sha, ["true"], cwd="out"), platform.clone, platform.check))
    assert refused.value.code == request_judgement.BAD_CWD and _worktrees(platform) == []


def test_after_a_folder_was_refused_the_same_label_and_commit_can_begin(platform):
    sha = platform.push({"frontend/marker.txt": "x"})
    with pytest.raises(runner.NotStarted):
        run(runner.start(_request(sha, ["true"], cwd="nope"), platform.clone, platform.check))
    assert run(_finished(platform, _request(sha, ["true"], cwd="frontend"))).exit_code == 0


def test_a_run_of_the_same_label_and_commit_that_is_going_is_refused_and_the_first_goes_on(platform):
    sha = platform.head
    release = platform.root / "release"

    async def scenario() -> tuple[str, str]:
        waiting = ["sh", "-c", f"while [ ! -f {release} ]; do sleep 0.05; done; echo done"]
        run_id = await runner.start(_request(sha, waiting), platform.clone, platform.check)
        with pytest.raises(runner.NotStarted) as refused:
            await runner.start(_request(sha, ["true"]), platform.clone, platform.check)
        assert refused.value.code == runner.DUPLICATE
        assert runner.current(run_id).state == run_state.RUNNING
        release.write_text("go")
        await runner._tasks[run_id]
        return run_id, Path(runner.current(run_id).log_path).read_text()

    assert run(scenario())[1] == "done\n"


def test_another_label_at_the_same_commit_runs_beside_it(platform):
    sha = platform.head
    release = platform.root / "release"
    waiting = ["sh", "-c", f"while [ ! -f {release} ]; do sleep 0.05; done"]

    async def scenario() -> list[int | None]:
        ids = [await runner.start(_request(sha, waiting, label=label), platform.clone, platform.check) for label in ("a", "b")]
        assert [runner.current(run_id).state for run_id in ids] == [run_state.RUNNING] * 2
        tasks = [runner._tasks[run_id] for run_id in ids]
        release.write_text("go")
        await asyncio.gather(*tasks)
        return [runner.current(run_id).exit_code for run_id in ids]

    assert run(scenario()) == [0, 0]


def test_a_worktree_a_gone_run_left_behind_is_taken_away_and_the_run_begins(platform):
    sha = platform.head
    git(platform.clone, "fetch", "-q", "origin")
    leftover = worktree.worktree_path(platform.clone, "unit:one", sha)
    worktree.add(platform.clone, leftover, sha)
    (leftover / "stale").write_text("x")
    state = run(_finished(platform, _request(sha, ["sh", "-c", "test ! -e stale"])))
    assert state.exit_code == 0 and _worktrees(platform) == []


def test_a_commit_that_is_not_there_is_not_started_and_no_worktree_is_made(platform):
    with pytest.raises(runner.NotStarted) as refused:
        run(runner.start(_request("0" * 40, ["true"]), platform.clone, platform.check))
    assert refused.value.code == runner.NOT_STARTED and "fetch" in str(refused.value)
    assert _worktrees(platform) == [] and runner._held == {}


def test_a_repository_with_no_clone_here_is_not_started(platform, tmp_path):
    with pytest.raises(runner.NotStarted) as refused:
        run(runner.start(_request("a" * 40, ["true"]), tmp_path / "missing", platform.check))
    assert refused.value.code == runner.NOT_STARTED


def test_a_run_that_this_backend_does_not_hold_is_lost_once_read_and_stays_lost(platform):
    state = run_state.RunState("a" * 32, REPO_NAME, "b" * 40, "unit", ["true"], run_state.RUNNING, None, "/log")
    run_state.save(state)
    assert runner.current(state.run_id).state == run_state.LOST
    assert run_state.load(state.run_id).state == run_state.LOST


def test_a_run_nobody_knows_is_none(platform):
    assert runner.current("c" * 32) is None and runner.current("../x") is None


def test_the_tail_is_the_last_200_lines(platform):
    log = platform.root / "long.log"
    log.write_text("".join(f"line {number}\n" for number in range(1000)))
    lines = run_state.tail(str(log)).splitlines()
    assert len(lines) == run_state.TAIL_LINES and lines[0] == "line 800" and lines[-1] == "line 999"
    assert run_state.tail(str(platform.root / "none.log")) == ""



def test_runs_last_written_7_days_ago_are_taken_away_but_a_running_one_and_newer_ones_stay(platform):
    old, newer, going = (run_state.new_run_id() for _ in range(3))
    for run_id, state in ((old, run_state.DONE), (newer, run_state.DONE), (going, run_state.RUNNING)):
        run_state.save(run_state.RunState(run_id, REPO_NAME, "a" * 40, "unit", ["true"], state, 0, str(run_state.log_path_of(run_id))))
        run_state.log_path_of(run_id).write_text("out\n")
    for run_id in (old, going):
        for path in (run_state.runs_dir() / f"{run_id}.json", run_state.log_path_of(run_id)):
            os.utime(path, (OLD_MTIME, OLD_MTIME))
    run_state.prune(now=OLD_MTIME + run_state.KEEP_SEC + 1)
    left = sorted(path.name for path in run_state.runs_dir().iterdir())
    assert left == sorted(f"{run_id}{suffix}" for run_id in (newer, going) for suffix in (".json", ".log"))
