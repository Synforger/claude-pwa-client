"""The commit a push's tests start from (`TEST_BASE`, which ci.yml passes with `ci_push_select: diff`), as `scripts/ci/run_tests.py`
reads it: a new branch and a commit the clone does not hold run every test, `TEST_SELECT=all` wins, and a run started by
hand or by the night (ci.yml sets TEST_SELECT=all alone) runs every test."""
from __future__ import annotations

import subprocess

from scripts.ci import run_tests

BEFORE = "a" * 40


def _git(held: set[str], changed: str):
    """A stand-in for git: `cat-file -e` holds the commits in `held`, `diff` lists `changed`."""
    def run_git(root, *words):
        if words[0] == "cat-file":
            return subprocess.CompletedProcess(words, 0 if words[2].split("^")[0] in held else 1, "", "")
        return subprocess.CompletedProcess(words, 0, f"{changed}\0", "")
    return run_git


def _clear(monkeypatch):
    for name in ("GITHUB_EVENT_NAME", "TEST_SELECT", "TEST_BASE", "TEST_SHARD", "GITHUB_BASE_REF"):
        monkeypatch.delenv(name, raising=False)


def test_the_change_after_a_push_is_what_came_after_test_base(tmp_path, monkeypatch):
    monkeypatch.setattr(run_tests.change_source, "run_git", _git({BEFORE}, "docs.md"))
    assert run_tests.read_changes_from_base(tmp_path, BEFORE).paths == ("docs.md",)


def test_a_new_branch_and_a_commit_the_clone_does_not_hold_cannot_be_read(tmp_path, monkeypatch):
    monkeypatch.setattr(run_tests.change_source, "run_git", _git({BEFORE}, "docs.md"))
    assert run_tests.read_changes_from_base(tmp_path, run_tests.NO_COMMIT).unreadable_reason
    assert run_tests.read_changes_from_base(tmp_path, "1" * 40).unreadable_reason


def test_test_select_all_wins_over_test_base_and_alone_runs_everything(tmp_path, monkeypatch):
    monkeypatch.setattr(run_tests.change_source, "run_git", _git({BEFORE}, "docs.md"))
    _clear(monkeypatch)
    monkeypatch.setenv("TEST_BASE", BEFORE)
    monkeypatch.setattr(run_tests, "read_rules", lambda root: None)
    monkeypatch.setattr(run_tests.related_tests, "choose", lambda paths, rules, facts: run_tests.related_tests.Plan(changes=paths))
    assert not run_tests.read_plan(tmp_path).runs_everything()
    monkeypatch.setenv("TEST_SELECT", "all")
    assert run_tests.read_plan(tmp_path).runs_everything()
    monkeypatch.delenv("TEST_BASE")
    assert run_tests.read_plan(tmp_path).runs_everything()   # a run by hand or by the night: ci.yml sets TEST_SELECT=all alone
