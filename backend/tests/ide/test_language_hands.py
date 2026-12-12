"""The rows of the hands that ask the editor's language servers (`ide/hands/`): what each takes, and the field it names
when the args are not its shape."""
from __future__ import annotations

import pytest

from backend.ide.hands import HANDS, BadArgs

PLACE_KINDS = ["definition", "references", "implementation", "type-definition"]


@pytest.mark.parametrize("kind", PLACE_KINDS)
def test_a_place_hand_takes_a_file_a_line_and_a_column_that_may_be_left_out(kind):
    assert HANDS[kind].flow == "query"
    assert HANDS[kind].check({"file": "/a.py", "line": 3, "column": 7}) == {"file": "/a.py", "line": 3, "column": 7}
    assert HANDS[kind].check({"file": "/a.py", "line": 3}) == {"file": "/a.py", "line": 3, "column": None}


def test_calls_takes_the_direction_in_or_out():
    args = {"file": "/a.py", "line": 3, "column": 1}
    assert HANDS["calls"].check({**args, "direction": "out"})["direction"] == "out"
    with pytest.raises(BadArgs) as refused:
        HANDS["calls"].check({**args, "direction": "up"})
    assert refused.value.message.startswith("args.direction: ")
    with pytest.raises(BadArgs) as missing:
        HANDS["calls"].check(args)
    assert missing.value.message.startswith("args.direction: ")


@pytest.mark.parametrize("kind", ["symbols", "problems"])
def test_a_file_hand_takes_only_the_file(kind):
    assert HANDS[kind].flow == "query"
    assert HANDS[kind].check({"file": "/a.py"}) == {"file": "/a.py"}
    with pytest.raises(BadArgs) as refused:
        HANDS[kind].check({"file": "/a.py", "line": 1})
    assert refused.value.message.startswith("args.line: ")


@pytest.mark.parametrize(("kind", "args", "field"), [
    ("definition", {"file": "a.py", "line": 1}, "args.file"),
    ("references", {"file": "/a.py", "line": 0}, "args.line"),
    ("implementation", {"file": "/a.py", "line": 1, "column": 0}, "args.column"),
    ("type-definition", {"file": "/a.py", "line": "1"}, "args.line"),
    ("symbols", {}, "args.file"),
    ("problems", {"file": "x"}, "args.file"),
])
def test_args_that_are_not_the_shape_of_the_row_are_refused_naming_the_field(kind, args, field):
    with pytest.raises(BadArgs) as refused:
        HANDS[kind].check(args)
    assert refused.value.message.startswith(f"{field}: ")
