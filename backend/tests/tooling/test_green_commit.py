"""The last commit whose gates were green (`scripts/ci/green_commit.py`): the newest successful push run behind this commit."""
from __future__ import annotations

from scripts.ci.green_commit import newest_green_behind

RUNS = [{"head_sha": "c3"}, {"head_sha": "c2"}, {"head_sha": "c1"}]


def test_the_newest_successful_run_behind_the_commit_is_the_last_green_one():
    assert newest_green_behind(RUNS, "c4", lambda commit: True) == "c3"


def test_the_run_of_the_commit_itself_and_a_commit_not_behind_it_are_passed_over():
    assert newest_green_behind(RUNS, "c3", lambda commit: True) == "c2"
    assert newest_green_behind(RUNS, "c4", lambda commit: commit == "c1") == "c1"


def test_with_no_run_behind_the_commit_there_is_none():
    assert newest_green_behind(RUNS, "c4", lambda commit: False) is None
    assert newest_green_behind([], "c4", lambda commit: True) is None
