"""Which requests to run a command are accepted, and the command line and the worktree's name that come of one."""
from __future__ import annotations

import pytest

from backend.remote_run import request_judgement as judgement
from backend.remote_run.request_judgement import Refusal, RunRequest

GOOD = {"repo": "proj", "ref": "ABCDEF1234", "label": "unit:backend", "command": ["task", "test"]}


def test_a_request_of_the_form_is_accepted_with_the_commit_in_lowercase():
    assert judgement.judge(GOOD, ["proj"]) == RunRequest("proj", "abcdef1234", "unit:backend", ("task", "test"))


@pytest.mark.parametrize("ref", ["a" * 7, "a" * 40])
def test_a_commit_of_7_to_40_digits_is_accepted(ref):
    assert isinstance(judgement.judge({**GOOD, "ref": ref}, ["proj"]), RunRequest)


@pytest.mark.parametrize("cwd, plain", [(None, None), (".", None), ("./", None), ("frontend", "frontend"), ("frontend/", "frontend"),
                                         ("a/../b", "b"), ("./a//b", "a/b"), ("..x", "..x"), ("a/..b", "a/..b")])
def test_a_folder_inside_the_root_is_accepted_in_its_plainest_form(cwd, plain):
    accepted = judgement.judge({**GOOD, "cwd": cwd}, ["proj"])
    assert isinstance(accepted, RunRequest) and accepted.cwd == plain


def test_a_request_with_no_folder_runs_in_the_root():
    assert judgement.judge(GOOD, ["proj"]).cwd is None


@pytest.mark.parametrize("changes, code", [
    ({"repo": "other"}, judgement.UNKNOWN_REPO),
    ({"repo": None}, judgement.UNKNOWN_REPO),
    ({"ref": "abcdef"}, judgement.BAD_REF),                   # 6 digits
    ({"ref": "a" * 41}, judgement.BAD_REF),
    ({"ref": "main"}, judgement.BAD_REF),
    ({"ref": "abcdefg"}, judgement.BAD_REF),                  # not hexadecimal
    ({"ref": 1234567}, judgement.BAD_REF),
    ({"label": "Unit"}, judgement.BAD_LABEL),
    ({"label": ":unit"}, judgement.BAD_LABEL),
    ({"label": "a" * 41}, judgement.BAD_LABEL),
    ({"label": "a b"}, judgement.BAD_LABEL),
    ({"label": "../x"}, judgement.BAD_LABEL),
    ({"label": ""}, judgement.BAD_LABEL),
    ({"command": []}, judgement.BAD_COMMAND),
    ({"command": [""]}, judgement.BAD_COMMAND),
    ({"command": "task test"}, judgement.BAD_COMMAND),
    ({"command": ["task", 3]}, judgement.BAD_COMMAND),
    ({"command": ["task\0"]}, judgement.BAD_COMMAND),
    ({"command": None}, judgement.BAD_COMMAND),
    ({"cwd": "/etc"}, judgement.BAD_CWD),
    ({"cwd": ".."}, judgement.BAD_CWD),
    ({"cwd": "../x"}, judgement.BAD_CWD),
    ({"cwd": "frontend/../.."}, judgement.BAD_CWD),
    ({"cwd": "a/../../b"}, judgement.BAD_CWD),
    ({"cwd": ""}, judgement.BAD_CWD),
    ({"cwd": 3}, judgement.BAD_CWD),
    ({"cwd": "a\0b"}, judgement.BAD_CWD),
])
def test_what_is_not_of_the_form_is_refused_with_its_code(changes, code):
    refused = judgement.judge({**GOOD, **changes}, ["proj"])
    assert isinstance(refused, Refusal) and refused.code == code and refused.message


@pytest.mark.parametrize("body", [None, [], "x", {}])
def test_a_body_that_is_not_a_request_is_refused(body):
    assert isinstance(judgement.judge(body, ["proj"]), Refusal)


def test_without_a_list_of_repositories_the_name_is_not_checked():
    assert isinstance(judgement.judge({**GOOD, "repo": "anything"}, None), RunRequest)


def test_the_worktree_is_named_by_the_label_with_colons_as_dashes_and_the_head_of_the_commit():
    assert judgement.worktree_name("unit:backend", "0123456789abcdef") == "unit-backend-0123456"


def test_the_command_goes_behind_the_heavy_run_door_by_its_absolute_path_when_the_commit_has_one_and_alone_when_it_has_not():
    assert judgement.command_line("unit", ("task", "test"), heavy_run="/w/.tooling/runners/heavy_run.py") == [
        "nice", "-n", "10", "python3", "/w/.tooling/runners/heavy_run.py", "--where", "local", "--label", "unit", "--", "task", "test"]
    assert judgement.command_line("unit", ("task", "test"), heavy_run=None) == ["nice", "-n", "10", "task", "test"]
