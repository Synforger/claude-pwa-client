"""The plan the setup action picks once for the whole run (`scripts/ci/run_tests.py`, `plan --share`): `task ci` uses it only when
it is told so and reads the same environment, stops when it reads another, and a pick that cannot read the base branch stops
as the sharded jobs' does."""
from __future__ import annotations

import pytest

from scripts.ci import related_tests, run_tests

PLAN = related_tests.Plan(backend_files=("backend/tests/x/test_b.py",), changes=("backend/b.py",))


def _environment(monkeypatch, **values: str) -> None:
    for name in (*run_tests.PLAN_INPUT_VARIABLES, run_tests.SHARD_VARIABLE, run_tests.SHARED_PLAN_VARIABLE):
        monkeypatch.delenv(name, raising=False)
    for name, value in values.items():
        monkeypatch.setenv(name, value)


def test_the_plan_a_step_kept_is_used_when_the_run_is_told_so_and_the_environment_is_the_same(tmp_path, monkeypatch):
    _environment(monkeypatch, TEST_BASE="a" * 40)
    run_tests.write_plan(tmp_path, PLAN)
    assert run_tests.load_shared_plan(tmp_path) is None   # not told so: every pick is a new one
    monkeypatch.setenv(run_tests.SHARED_PLAN_VARIABLE, run_tests.SHARED_PLAN_VALUE)
    assert run_tests.load_shared_plan(tmp_path) == PLAN
    assert run_tests.pick_plan(tmp_path, "plan", shared=False).backend_files == PLAN.backend_files


def test_a_plan_picked_under_other_values_stops_the_step_and_names_both(tmp_path, monkeypatch):
    _environment(monkeypatch, TEST_BASE="a" * 40)
    run_tests.write_plan(tmp_path, PLAN)
    _environment(monkeypatch, TEST_SELECT="all", TEST_PLAN_SHARED="true")
    with pytest.raises(SystemExit, match="TEST_SELECT"):
        run_tests.load_shared_plan(tmp_path)


def test_a_run_told_of_a_shared_plan_that_was_never_kept_stops(tmp_path, monkeypatch):
    _environment(monkeypatch, TEST_PLAN_SHARED="true")
    with pytest.raises(SystemExit, match="kept no plan"):
        run_tests.load_shared_plan(tmp_path)


def test_a_pick_for_the_run_stops_when_the_base_branch_cannot_be_fetched_without_a_shard(tmp_path, monkeypatch):
    _environment(monkeypatch)
    failure = run_tests.change_source.ChangeSet((), f"{run_tests.FETCH_FAILURE_PREFIX} origin")
    monkeypatch.setattr(run_tests.change_source, "read_base_branch", lambda root: "develop")
    monkeypatch.setattr(run_tests.change_source, "read_changes", lambda root, base: failure)
    monkeypatch.setattr(run_tests, "read_rules", lambda root: None)
    assert run_tests.read_plan(tmp_path).runs_everything()   # alone, in one job, every test is the safe pick
    with pytest.raises(SystemExit, match="run this job again"):
        run_tests.read_plan(tmp_path, shared=True)
