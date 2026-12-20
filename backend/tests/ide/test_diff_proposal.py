"""The hand `diff` (`ide/hands/diff_proposal.py`): the file and the proposal the window gets, and the title it is shown
under."""
from __future__ import annotations

import pytest

from backend.ide.hands import HANDS, BadArgs


def test_the_window_gets_the_file_the_proposal_and_the_title_as_they_were_sent():
    args = {"file": "/work/a.py", "proposal": "x = 2\n", "title": "rename x"}
    assert HANDS["diff"].check(args) == args
    assert HANDS["diff"].flow == "action" and HANDS["diff"].flat is None


@pytest.mark.parametrize("args", [
    {"file": "/work/src/a.py", "proposal": "x"},
    {"file": "/work/src/a.py", "proposal": "x", "title": None},
    {"file": "/work/src/a.py", "proposal": "x", "title": ""},
])
def test_a_proposal_with_no_title_is_named_after_the_file(args):
    assert HANDS["diff"].check(args)["title"] == "a.py (proposal)"


def test_an_empty_proposal_is_a_proposal_to_empty_the_file():
    assert HANDS["diff"].check({"file": "/a.py", "proposal": ""})["proposal"] == ""


@pytest.mark.parametrize(("args", "field"), [
    ({"file": "a.py", "proposal": "x"}, "args.file"),
    ({"proposal": "x"}, "args.file"),
    ({"file": "/a.py"}, "args.proposal"),
    ({"file": "/a.py", "proposal": 3}, "args.proposal"),
    ({"file": "/a.py", "proposal": "x", "title": 3}, "args.title"),
    ({"file": "/a.py", "proposal": "x", "line": 3}, "args.line"),
])
def test_args_that_are_not_the_shape_of_the_row_are_refused_naming_the_field(args, field):
    with pytest.raises(BadArgs) as refused:
        HANDS["diff"].check(args)
    assert refused.value.message.startswith(f"{field}: ")
